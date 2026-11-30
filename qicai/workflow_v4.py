"""器材工作台 V4：在现有 server.py / ui_upgrade.py 上运行，不包含真实数据。
启动：python3 workflow_v4.py。所有库存操作使用 SQLite 写事务。
"""
import base64, datetime as dt, json, os, sqlite3, threading
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
import server as app
import ui_upgrade as ui

P=app.PREFIX
LOCK=threading.RLock()
NUM="CAST(COALESCE(NULLIF(qty_out,''),'0') AS INTEGER)-CAST(COALESCE(NULLIF(qty_in,''),'0') AS INTEGER)"
HTML="text/html; charset=utf-8"
class Invalid(Exception): pass

def rows(c,sql,args=()):
    return [dict(x) for x in c.execute(sql,args)]
def one(c,sql,args=()):
    return next(iter(rows(c,sql,args)),None)
def integer(v):
    if isinstance(v,bool): raise Invalid("数量必须为正整数")
    try:
        n=int(v)
        if n<=0 or float(v)!=n: raise ValueError()
        return n
    except (TypeError,ValueError,OverflowError): raise Invalid("数量必须为正整数")
def due(v):
    v=str(v or "").strip()
    if not v:return ""
    try:return dt.datetime.fromisoformat(v+("T23:59" if len(v)==10 else "")).strftime("%Y-%m-%d %H:%M")
    except ValueError:raise Invalid("预计归还时间格式无效")
def log(c,user,action,code="",detail=""):
    c.execute("INSERT INTO ops(username,action,asset_code,detail) VALUES(?,?,?,?)",(user,action,code,detail))
def init():
    app.init_db()
    with app.db() as c:
        c.execute("BEGIN IMMEDIATE")
        for table,col,decl in [("assets","availability","TEXT DEFAULT 'active'"),("pending","due_at","TEXT DEFAULT ''"),("repairs","founder","TEXT DEFAULT ''"),("repairs","handle_status","TEXT DEFAULT ''"),("repairs","fixer","TEXT DEFAULT ''")]:
            if col not in [r[1] for r in c.execute("PRAGMA table_info("+table+")")]:
                c.execute("ALTER TABLE "+table+" ADD COLUMN "+col+" "+decl)
        c.executescript("""CREATE TABLE IF NOT EXISTS v4_inspections(id INTEGER PRIMARY KEY,pending_id INTEGER UNIQUE REFERENCES pending(id),asset_id INTEGER NOT NULL REFERENCES assets(id),person_id INTEGER REFERENCES people(id),result TEXT NOT NULL,note TEXT DEFAULT '',photo TEXT DEFAULT '',reviewer TEXT,created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS v4_batches(user TEXT NOT NULL,request_id TEXT NOT NULL,payload TEXT NOT NULL,result TEXT NOT NULL,PRIMARY KEY(user,request_id));
CREATE INDEX IF NOT EXISTS v4_pending_active ON pending(asset_id,person_id,ptype,status);
CREATE INDEX IF NOT EXISTS v4_txns_active ON txns(asset_id,person_id,checkin_at);""")
        c.commit()
def asset(c,aid):
    a=one(c,"SELECT a.*,COALESCE(cat.is_consumable,0) is_consumable FROM assets a LEFT JOIN categories cat ON cat.name=a.category WHERE a.id=?",(aid,))
    if not a:raise Invalid("器材不存在")
    return a
def person(c,name):
    if not name:raise Invalid("登录信息异常")
    p=one(c,"SELECT id FROM people WHERE name=? ORDER BY id LIMIT 1",(name,))
    return p["id"] if p else c.execute("INSERT INTO people(name) VALUES(?)",(name,)).lastrowid
def open_qty(c,aid,pid=None):
    return int(c.execute("SELECT COALESCE(SUM(MAX(0,"+NUM+")),0) FROM txns WHERE asset_id=? AND checkin_at=''"+(" AND person_id=?" if pid is not None else ""),(aid,pid) if pid is not None else (aid,)).fetchone()[0])
def pending_qty(c,aid,kind="out"):
    return int(c.execute("SELECT COALESCE(SUM(qty),0) FROM pending WHERE asset_id=? AND ptype=? AND status='pending'",(aid,kind)).fetchone()[0])
def blocked_status(a):
    return str(a.get("status") or "").strip().startswith(("维修","故障","长期领用","停用","报废","私有"))
def can_out(a):
    return not a["is_consumable"] and a["availability"]=="active" and not blocked_status(a)
def change_stock(c,aid,delta):
    if c.execute("UPDATE assets SET stock=stock+? WHERE id=? AND stock+?>=0 AND stock+?<=CAST(COALESCE(NULLIF(qty,''),'1') AS INTEGER)",(delta,aid,delta,delta)).rowcount!=1:raise Invalid("库存不足或台账数量异常，请核对")
def loan(c,a,pid,n,user,due_at,note):
    return c.execute("INSERT INTO txns(asset_id,person_id,due_at,note,op_out,qty_out) VALUES(?,?,?,?,?,?)",(a["id"],pid,due_at,note,user,str(n))).lastrowid
def return_items(c,a,pid,n,user):
    if n>open_qty(c,a["id"],pid):raise Invalid("归还数量超过实际未归还数量")
    change_stock(c,a["id"],n)
    args=(a["id"],pid) if pid is not None else (a["id"],)
    for t in rows(c,"SELECT id,CAST(qty_out AS INTEGER) o,CAST(COALESCE(NULLIF(qty_in,''),'0') AS INTEGER) i FROM txns WHERE asset_id=? AND checkin_at=''"+(" AND person_id=?" if pid is not None else "")+" ORDER BY id",args):
        if n<=0:break
        take=min(max(0,(t["o"] or 0)-t["i"]),n)
        if not take:continue
        c.execute("UPDATE txns SET qty_in=?,op_in=?,checkin_at=CASE WHEN ?>=CAST(qty_out AS INTEGER) THEN datetime('now','localtime') ELSE '' END WHERE id=?",(str(t["i"]+take),user,t["i"]+take,t["id"]))
        n-=take
    if n:raise Invalid("流水数量不一致")
def operate(c,role,user,kind,b):
    a=asset(c,integer(b.get("asset_id")));aid=a["id"]
    note=str(b.get("note") or "")[:2000]
    if role not in ("admin","staff"):raise Invalid("只读账号不能办理借还")
    if kind=="out":
        n=integer(b.get("qty",1));d=due(b.get("due_at"))
        if not can_out(a):raise Invalid(a["name"]+" 当前不可借出")
        if role=="staff" and (not d or d<=dt.datetime.now().strftime("%Y-%m-%d %H:%M")):raise Invalid("请选择未来的预计归还时间")
        pid=person(c,user) if role=="staff" else integer(b.get("person_id"))
        if not one(c,"SELECT id FROM people WHERE id=?",(pid,)):raise Invalid("借用人不存在")
        if role=="staff" and one(c,"SELECT id FROM pending WHERE asset_id=? AND person_id=? AND ptype='out' AND status='pending'",(aid,pid)):raise Invalid(a["name"]+" 已有待审核借出申请")
        change_stock(c,aid,-n)
        if role=="staff" and not a["exempt"]:
            i=c.execute("INSERT INTO pending(ptype,asset_id,person_id,qty,requester,status,note,due_at) VALUES('out',?,?,?,?,'pending',?,?)",(aid,pid,n,user,note,d)).lastrowid
            log(c,user,"申请借出",a["code"],str(n));return {"pending":i,"msg":"已预占库存，待审核"}
        i=loan(c,a,pid,n,user,d,note);log(c,user,"借出",a["code"],str(n));return {"id":i,"msg":"已借出"}
    pid=person(c,user) if role=="staff" else (integer(b["person_id"]) if b.get("person_id") else None)
    maxn=open_qty(c,aid,pid)
    n=integer(b.get("qty",maxn))
    if n>maxn:raise Invalid(a["name"]+" 实际待归还数量不足")
    if role=="staff":
        if one(c,"SELECT id FROM pending WHERE asset_id=? AND person_id=? AND ptype='in' AND status='pending'",(aid,pid)):raise Invalid(a["name"]+" 已有待审核归还申请")
        i=c.execute("INSERT INTO pending(ptype,asset_id,person_id,qty,requester,status,note) VALUES('in',?,?,?,?,'pending',?)",(aid,pid,n,user,note)).lastrowid
        log(c,user,"申请归还",a["code"],str(n));return {"pending":i,"msg":"待库管验货"}
    if pending_qty(c,aid,"in"):raise Invalid("存在待验货申请，请先处理审核")
    return_items(c,a,pid,n,user);log(c,user,"直接归还",a["code"],str(n));return {"ok":1,"msg":"已归还"}
def inspection(b):
    result=b.get("inspection","")
    note=str(b.get("inspection_note") or "").strip()[:2000]
    photo=b.get("photo") or ""
    if result not in ("完好","损坏","缺少配件"):raise Invalid("请选择验货结果")
    if result!="完好" and (not note or not photo):raise Invalid("异常归还需说明及拍照")
    if photo:
        if not isinstance(photo,str) or len(photo)>3000000:raise Invalid("照片过大")
        try:
            data=base64.b64decode(photo.split(",",1)[1],validate=True)
            if photo.startswith("data:image/jpeg;base64,") and data.startswith(b"\xff\xd8\xff"):pass
            elif photo.startswith("data:image/png;base64,") and data.startswith(b"\x89PNG\r\n\x1a\n"):pass
            else:raise ValueError()
        except (ValueError,IndexError):raise Invalid("仅接受 JPEG/PNG 照片")
    return result,note,photo
def review(c,role,user,b,cancel=False):
    p=one(c,"SELECT * FROM pending WHERE id=?",(integer(b.get("id")),))
    if not p or p["status"]!="pending":raise Invalid("申请不存在或已处理")
    if cancel:
        if role!="admin" and (role!="staff" or p["requester"]!=user):raise Invalid("只能撤销自己的申请")
        action="reject";reason="申请人撤销"
    else:
        if role!="admin":raise Invalid("需要库管权限")
        action=b.get("action");reason=str(b.get("reason") or "").strip()[:2000]
        if action not in ("approve","reject"):raise Invalid("无效审核操作")
    a=asset(c,p["asset_id"]);n=integer(p["qty"])
    if action=="approve":
        if p["ptype"]=="out":
            if not can_out(a):raise Invalid("器材已不可借出，请驳回并释放预占")
            loan(c,a,p["person_id"],n,p["requester"],p["due_at"],p["note"] or "")
        else:
            result,note,photo=inspection(b)
            return_items(c,a,p["person_id"],n,user)
            c.execute("INSERT INTO v4_inspections(pending_id,asset_id,person_id,result,note,photo,reviewer) VALUES(?,?,?,?,?,?,?)",(p["id"],a["id"],p["person_id"],result,note,photo,user))
            if result!="完好":
                c.execute("UPDATE assets SET availability='paused',repair_note=? WHERE id=?",(result+"："+note,a["id"]))
                c.execute("INSERT INTO repairs(asset_id,repair_note,founder,handle_status) VALUES(?,?,?,'待处理')",(a["id"],result+"："+note,user))
    elif p["ptype"]=="out":change_stock(c,a["id"],n)
    c.execute("UPDATE pending SET status=?,reviewer=?,reason=?,reviewed_at=datetime('now','localtime') WHERE id=?",("approved" if action=="approve" else "rejected",user,reason,p["id"]))
    log(c,user,"撤销申请" if cancel else ("审核通过" if action=="approve" else "审核驳回"),a["code"],str(p["id"]));return {"ok":1}
def availability(c,user,ids,state):
    if state not in ("active","paused","archived"):raise Invalid("无效资产状态")
    if not isinstance(ids,list) or not ids:raise Invalid("请选择器材")
    for aid in set(map(integer,ids)):
        a=asset(c,aid)
        if state=="archived" and (open_qty(c,aid) or pending_qty(c,aid) or pending_qty(c,aid,"in")):raise Invalid(a["name"]+" 有在借或待审记录，请先处理")
        if state=="active" and blocked_status(a):raise Invalid(a["name"]+" 的设备状态仍限制借用，请先核验并更新状态")
        if state=="active" and a["availability"]=="paused":
            c.execute("UPDATE repairs SET fixed_at=datetime('now','localtime'),handle_status='已处理' WHERE asset_id=? AND fixed_at=''",(aid,))
        c.execute("UPDATE assets SET availability=? WHERE id=?",(state,aid))
        log(c,user,{"active":"启用","paused":"暂停借用","archived":"归档"}[state],a["code"],a["name"])
    return {"ok":1,"deleted":len(set(ids)),"msg":"已更新资产状态，历史记录保留"}
def assets(c,params,role):
    sql="SELECT a.*,COALESCE(cat.is_consumable,0) is_consumable FROM assets a LEFT JOIN categories cat ON cat.name=a.category WHERE 1=1";args=[]
    get=lambda k,d="":params.get(k,[d])[0]
    if role=="staff" or not get("availability"):sql+=" AND a.availability!='archived'"
    elif get("availability")!="all":
        sql+=" AND a.availability=?";args.append(get("availability"))
    for k,col in [("cat","category"),("wh","warehouse"),("status","status")]:
        if get(k) not in ("","全部"):
            if k=="status" and get(k)=="维修":sql+=" AND (a.status LIKE '维修%' OR a.status LIKE '故障%' OR (a.availability='paused' AND EXISTS(SELECT 1 FROM repairs r WHERE r.asset_id=a.id AND r.fixed_at='')))"
            else:sql+=" AND a."+col+"=?";args.append(get(k))
    if get("kw"):
        cols=["name","code","location","pos_code","warehouse","holder","spec","serial_no","brand"]
        sql+=" AND ("+" OR ".join("a."+x+" LIKE ?" for x in cols)+")";args+=["%"+get("kw")+"%"]*len(cols)
    data=rows(c,sql+" ORDER BY a.id DESC",args)
    for a in data:
        a["out"]=open_qty(c,a["id"]);a["reserved"]=pending_qty(c,a["id"]);a["can_borrow"]=can_out(a);a["borrowed"]="借出" if a["out"] else "在库"
    return data
def stock_available(a):
    """Same predicate used by the dashboard and its detail lists."""
    return a["can_borrow"] or (a["is_consumable"] and a["availability"]=="active" and not blocked_status(a))

METRIC_KEYS=("total","available","borrowed","reserved","pending","overdue","unavailable","repair")

def metric_details(c,key,active=None,now=None):
    if key not in METRIC_KEYS:raise Invalid("无效统计项目")
    if active is None:active=assets(c,{},"admin")
    now=now or dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    result=[]
    if key in ("total","available","unavailable","repair"):
        for a in active:
            if key=="total":n=app._num(a["qty"],1)
            elif key=="available":n=app._num(a["stock"],0) if stock_available(a) else 0
            elif key=="unavailable":n=app._num(a["stock"],0) if not stock_available(a) else 0
            else:n=int(blocked_status(a) or a["availability"]=="paused")
            if n<=0:continue
            result.append({k:a.get(k) for k in ("id","code","name","warehouse","pos_code","location","status","availability","qty","stock","reserved","out","is_consumable","repair_note")} | {"amount":n})
    elif key in ("borrowed","overdue"):
        sql="SELECT t.id,t.asset_id,t.person_id,t.checkout_at,t.due_at,a.code,a.name,p.name person_name,("+NUM+") remaining FROM txns t LEFT JOIN assets a ON a.id=t.asset_id LEFT JOIN people p ON p.id=t.person_id WHERE t.checkin_at=''"
        args=[]
        if key=="borrowed":sql+=" AND a.availability!='archived' AND ("+NUM+")>0"
        else:sql+=" AND t.due_at!='' AND t.due_at<?";args.append(now)
        for x in rows(c,sql+" ORDER BY t.checkout_at DESC,t.id DESC",args):
            x["amount"]=x["remaining"] if key=="borrowed" else 1
            x["overdue"]=bool(x["due_at"] and x["due_at"]<now)
            result.append(x)
    else:
        sql="SELECT t.id,t.asset_id,t.ptype,t.qty,t.requester,t.created_at,t.due_at,a.code,a.name FROM pending t LEFT JOIN assets a ON a.id=t.asset_id WHERE t.status='pending'"
        if key=="reserved":sql+=" AND t.ptype='out' AND a.availability!='archived'"
        for x in rows(c,sql+" ORDER BY t.created_at DESC,t.id DESC"):
            x["amount"]=int(x["qty"] or 0) if key=="reserved" else 1
            result.append(x)
    return {"key":key,"total":sum(x["amount"] for x in result),"items":result,"unit":"条" if key in ("pending","overdue") else "档" if key=="repair" else "件"}

def stats(c):
    data=assets(c,{"availability":["all"]},"admin")
    active=[a for a in data if a["availability"]!="archived"]
    now=dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    result={key:metric_details(c,key,active,now)["total"] for key in METRIC_KEYS}
    result.update(records=len(active),physical=sum(app._num(a["stock"],0)+a["reserved"] for a in active),archived=len(data)-len(active))
    return result

def save_count(c,user,b):
    wh=str(b.get("warehouse") or "");day=str(b.get("check_date") or dt.date.today())
    try:dt.date.fromisoformat(day)
    except ValueError:raise Invalid("盘点日期无效")
    items=b.get("items")
    if not isinstance(items,list) or not items:raise Invalid("没有已确认盘点项")
    seen=set()
    for it in items:
        a=asset(c,integer(it.get("asset_id")))
        if a["id"] in seen or a["warehouse"]!=wh or a["availability"]=="archived":raise Invalid("盘点重复或库房不匹配")
        seen.add(a["id"]);result=it.get("actual_result");note=str(it.get("diff_note") or "")[:2000]
        if result not in ("在库","在借","缺失","数量异常","维修"):raise Invalid("盘点结果无效")
        if result in ("缺失","数量异常","维修") and not note:raise Invalid("异常项请填写说明")
        ledger="在借" if open_qty(c,a["id"]) else ("维修" if a["status"]=="维修" else "在库")
        c.execute("INSERT INTO stocktakes(check_date,warehouse,asset_id,code,name,ledger_status,actual_result,diff_note,handler) VALUES(?,?,?,?,?,?,?,?,?)",(day,wh,a["id"],a["code"],a["name"],ledger,result,note,user))
    log(c,user,"扫码盘点",wh,str(len(seen)));return {"saved":len(seen)}
def work_page(role,user):
    return ui.shell("恩万 · 器材工作台",user,'<div id="v4work" class="panel">读取中…</div>','<script src="'+P+'/workflow_ui.js"></script><script>V4.work('+json.dumps(role)+')</script>',navigation=False)
class Handler(ui.Handler):
    def do_GET(self):
        u=urlparse(self.path);p=u.path;qs=parse_qs(u.query)
        if p=="/workflow_ui.js":
            return self._send(200,Path(__file__).with_name("workflow_ui.js").read_text(encoding="utf-8"),"application/javascript; charset=utf-8")
        if p=="/workflow" or p in ("/api/assets","/api/v4/stats","/api/v4/metric","/api/v4/scan","/api/v4/loans","/api/v4/inspections","/api/v4/inspection-photo","/api/v4/count","/api/v4/ops","/api/out") or p.startswith("/a/") or p in ("/","/index","/admin","/labels"):
            if not self._authed():return self._deny(p)
            role,user=self._role(),self._user()
            if role not in ("staff","admin","viewer"):return self._send(403,{"error":"无权限"})
            if p=="/workflow":
                if role=="viewer":return self._send(403,{"error":"只读账号不能操作"})
                return self._send(200,work_page(role,user),HTML)
            with app.db() as c:
                if p=="/api/assets":return self._send(200,assets(c,qs,role))
                if p=="/api/v4/metric":
                    if role!="admin":return self._send(403,{"error":"需要库管权限"})
                    key=qs.get("key",[""])[0]
                    try:
                        c.execute("BEGIN")
                        return self._send(200,metric_details(c,key))
                    except Invalid as ex:return self._send(400,{"error":str(ex)})
                if p=="/api/v4/stats":
                    if role=="staff":return self._send(403,{"error":"需要管理权限"})
                    c.execute("BEGIN")
                    return self._send(200,stats(c))
                if p=="/api/v4/scan":
                    code=qs.get("code",[""])[0];a=one(c,"SELECT id FROM assets WHERE code=?",(code,))
                    if not a:return self._send(404,{"error":"器材不存在"})
                    a=asset(c,a["id"]);a["can_borrow"]=can_out(a)
                    a["mine"]=0;a["pending"]=[]
                    if role=="staff":
                        pp=one(c,"SELECT id FROM people WHERE name=? ORDER BY id LIMIT 1",(user,))
                        if pp:a["mine"]=open_qty(c,a["id"],pp["id"])
                        a["pending"]=rows(c,"SELECT id,ptype,qty,due_at,created_at FROM pending WHERE asset_id=? AND requester=? AND status='pending'",(a["id"],user))
                    return self._send(200,a)
                if p=="/api/v4/loans":
                    if role!="staff":return self._send(403,{"error":"摄影师专用"})
                    return self._send(200,rows(c,"SELECT t.id,a.code,a.name,a.pos_code,t.checkout_at,t.due_at,("+NUM+") remaining FROM txns t JOIN assets a ON a.id=t.asset_id JOIN people p ON p.id=t.person_id WHERE p.name=? AND t.checkin_at='' ORDER BY t.checkout_at DESC",(user,)))
                if p=="/api/out":
                    if role=="staff":return self._send(403,{"error":"需要管理权限"})
                    result=rows(c,"SELECT t.*,a.code,a.name AS asset_name,p.name AS person_name,("+NUM+") remaining FROM txns t JOIN assets a ON a.id=t.asset_id JOIN people p ON p.id=t.person_id WHERE t.checkin_at='' ORDER BY t.checkout_at DESC")
                    for x in result:x["overdue"]=bool(x["due_at"] and due(x["due_at"])<dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
                    return self._send(200,result)
                if p=="/api/v4/ops":
                    if role!="admin":return self._send(403,{"error":"需要库管权限"})
                    try:
                        page=max(1,min(100000,int(qs.get("page",["1"])[0])))
                        size=max(1,min(100,int(qs.get("size",["30"])[0])))
                        filters=[];args=[]
                        for key,col in (("user","username"),("action","action"),("code","asset_code")):
                            v=qs.get(key,[""])[0].strip()
                            if v:filters.append(col+" LIKE ?");args.append("%"+v+"%")
                        for key,op in (("start",">="),("end","<")):
                            v=qs.get(key,[""])[0]
                            if v:
                                day=dt.date.fromisoformat(v)
                                if key=="end":day+=dt.timedelta(days=1)
                                filters.append("created_at"+op+"?");args.append(day.isoformat())
                        where=(" WHERE "+" AND ".join(filters)) if filters else ""
                        total=c.execute("SELECT COUNT(*) FROM ops"+where,args).fetchone()[0]
                        data=rows(c,"SELECT id,username,action,asset_code,detail,created_at FROM ops"+where+" ORDER BY id DESC LIMIT ? OFFSET ?",args+[size,(page-1)*size])
                        return self._send(200,{"items":data,"total":total,"page":page,"size":size})
                    except (ValueError,OverflowError):return self._send(400,{"error":"筛选日期或页码无效"})
                if p=="/api/v4/count":
                    if role!="admin":return self._send(403,{"error":"需要库管权限"})
                    wh=qs.get("warehouse",[""])[0];day=qs.get("check_date",[""])[0]
                    return self._send(200,rows(c,"SELECT s.* FROM stocktakes s JOIN (SELECT MAX(id) id FROM stocktakes WHERE warehouse=? AND check_date=? GROUP BY asset_id) latest ON s.id=latest.id",(wh,day)))
                if p=="/api/v4/inspections":
                    if role!="admin":return self._send(403,{"error":"需要库管权限"})
                    return self._send(200,rows(c,"SELECT i.id,i.result,i.note,i.reviewer,i.created_at,i.photo!='' has_photo,a.code,a.name FROM v4_inspections i JOIN assets a ON a.id=i.asset_id ORDER BY i.id DESC LIMIT 200"))
                if p=="/api/v4/inspection-photo":
                    if role!="admin":return self._send(403,{"error":"需要库管权限"})
                    x=one(c,"SELECT photo FROM v4_inspections WHERE id=?",(qs.get("id",[""])[0],))
                    if not x or not x["photo"]:return self._send(404,{"error":"照片不存在"})
                    header,data=x["photo"].split(",",1);raw=base64.b64decode(data);mime="image/png" if "image/png" in header else "image/jpeg"
                    self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(raw)));self.send_header("Cache-Control","private, no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(raw);return
            if p.startswith("/a/") and role=="staff":
                code=unquote(p.rsplit("/",1)[-1])
                return self._send(200,work_page(role,user).replace("V4.work("+json.dumps(role)+")","V4.work("+json.dumps(role)+","+json.dumps(code).replace("<","\\u003c")+")"),HTML)
            if p in ("/","/index","/admin","/labels"):
                if role=="staff":
                    if p in ("/admin","/labels"):return self._send(403,{"error":"需要库管权限"})
                    html=ui.shell("恩万器材",user,ui.STAFF,ui.STAFF_JS.replace("__P__",json.dumps(P)).replace("借出或预占：","实际借出：").replace("h(x.out)+","h(x.out)+' · 预占：'+h(x.reserved)+"))
                else:html=ui.admin_page(role)
                return self._send(200,html.replace("</head>","<script>window.V4_INITIAL_HASH=location.hash</script></head>",1).replace("</body>",'<script src="'+P+'/workflow_ui.js"></script><script>V4.enhance('+json.dumps(role)+')</script></body>'),HTML)
        return super().do_GET()
    def do_POST(self):
        path=urlparse(self.path).path
        handled={"/api/checkout","/api/checkin","/api/pending/review","/api/pending/cancel","/api/v4/batch","/api/assets/delete","/api/v4/availability","/api/v4/stocktake","/api/consume","/api/v4/repair-finish","/api/people/delete"}
        with LOCK:
            if path not in handled:
                if path in ("/api/assets/update","/api/assets/bulk","/api/assets/bulk-xlsx","/api/assets","/api/asset/status"):
                    if not self._authed():return self._deny(path)
                    if self._role()!="admin":return self._send(403,{"error":"需要库管权限"})
                    self._body_cache=self._read_body()
                    try:
                        b=self._body_cache
                        if path=="/api/assets/update":
                            with app.db() as c:
                                a=asset(c,integer(b.get("id")));committed=open_qty(c,a["id"])+pending_qty(c,a["id"])
                                if app._num(b.get("qty",a["qty"]),0)<committed or (b.get("status")=="长期领用" and committed):raise Invalid("存在借用或预占，不能减至已占数量以下或改长期领用")
                        if path in ("/api/assets/bulk","/api/assets/bulk-xlsx"):
                            with app.db() as c:
                                if one(c,"SELECT id FROM pending WHERE status='pending' LIMIT 1") or one(c,"SELECT id FROM txns WHERE checkin_at='' LIMIT 1"):
                                    raise Invalid("存在在借或预占；为避免旧导入程序覆盖库存，请先完成相关借还或用单条编辑")
                        return super().do_POST()
                    except (Invalid,TypeError,ValueError,AttributeError) as ex:return self._send(400,{"error":str(ex)})
                    finally:del self._body_cache
                return super().do_POST()
            if not self._authed():return self._deny(path)
            role,user=self._role(),self._user()
            if role not in ("staff","admin"):return self._send(403,{"error":"需要操作权限"})
            if path in ("/api/pending/review","/api/assets/delete","/api/v4/availability","/api/v4/stocktake","/api/consume","/api/v4/repair-finish","/api/people/delete") and role!="admin":return self._send(403,{"error":"需要库管权限"})
            if int(self.headers.get("Content-Length",0))>3500000:return self._send(413,{"error":"请求过大"})
            b=self._read_body()
            if not isinstance(b,dict):return self._send(400,{"error":"参数错误"})
            try:
                with app.db() as c:
                    c.execute("BEGIN IMMEDIATE")
                    if path in ("/api/checkout","/api/checkin"):result=operate(c,role,user,"out" if path.endswith("checkout") else "in",b)
                    elif path.startswith("/api/pending/"):result=review(c,role,user,b,path.endswith("cancel"))
                    elif path=="/api/v4/batch":
                        if role!="staff":raise Invalid("批量借还仅摄影师使用")
                        items=b.get("items");kind=b.get("kind");rid=str(b.get("request_id") or "")
                        if kind not in ("out","in") or not isinstance(items,list) or not 1<=len(items)<=50 or not 8<=len(rid)<=100:raise Invalid("无效批量请求")
                        payload=json.dumps({"kind":kind,"items":items},sort_keys=True,ensure_ascii=False);old=one(c,"SELECT payload,result FROM v4_batches WHERE user=? AND request_id=?",(user,rid))
                        if old:
                            if old["payload"]!=payload:raise Invalid("重复请求编号")
                            result=json.loads(old["result"])
                        else:
                            ids=[integer(x.get("asset_id")) for x in items]
                            if len(set(ids))!=len(ids):raise Invalid("重复器材，请合并数量")
                            result={"results":[operate(c,role,user,kind,x) for x in items],"ok":1}
                            c.execute("INSERT INTO v4_batches(user,request_id,payload,result) VALUES(?,?,?,?)",(user,rid,payload,json.dumps(result,ensure_ascii=False)))
                    elif path in ("/api/assets/delete","/api/v4/availability"):result=availability(c,user,b.get("ids") or [b.get("id")], "archived" if path.endswith("delete") else b.get("state"))
                    elif path=="/api/v4/stocktake":result=save_count(c,user,b)
                    elif path=="/api/people/delete":
                        pid=integer(b.get("id"))
                        if one(c,"SELECT id FROM txns WHERE person_id=? LIMIT 1",(pid,)) or one(c,"SELECT id FROM pending WHERE person_id=? LIMIT 1",(pid,)):
                            raise Invalid("人员存在历史借还或审核记录，不能删除；可保留人员档案")
                        c.execute("DELETE FROM people WHERE id=?",(pid,))
                        log(c,user,"删除人员","",str(pid));result={"ok":1}
                    elif path=="/api/v4/repair-finish":
                        aid=integer(b.get("asset_id"));a=asset(c,aid)
                        if a["availability"]=="archived":raise Invalid("已归档器材不能结束维修")
                        if not one(c,"SELECT id FROM repairs WHERE asset_id=? AND COALESCE(fixed_at,'')='' LIMIT 1",(aid,)) and not str(a["status"] or "").startswith(("维修","故障")):
                            raise Invalid("没有待处理维修")
                        if str(a["status"] or "").startswith(("私有","长期领用","报废","停用")):raise Invalid("设备状态限制恢复借用，请先核对")
                        c.execute("UPDATE repairs SET fixed_at=datetime('now','localtime'),handle_status='已处理',fixer=? WHERE asset_id=? AND COALESCE(fixed_at,'')='' ",(user,aid))
                        c.execute("UPDATE assets SET availability='active',status=CASE WHEN status LIKE '维修%' OR status LIKE '故障%' THEN '正常' ELSE status END WHERE id=?",(aid,))
                        log(c,user,"维修完成",a["code"],str(b.get("note") or "")[:2000]);result={"ok":1}
                    elif path=="/api/consume":
                        a=asset(c,integer(b.get("asset_id")));n=integer(b.get("qty"))
                        if not a["is_consumable"] or a["availability"]!="active" or blocked_status(a):raise Invalid("该耗材不可领用")
                        change_stock(c,a["id"],-n)
                        c.execute("INSERT INTO consume_txns(asset_id,qty,person,used_for,note) VALUES(?,?,?,?,?)",(a["id"],n,b.get("person") or user,b.get("used_for") or "",b.get("note") or ""))
                        log(c,user,"领用耗材",a["code"],str(n));result={"ok":1}
                    c.commit()
                return self._send(200,result)
            except (Invalid,ValueError,TypeError,AttributeError) as ex:return self._send(400,{"error":str(ex)})
            except sqlite3.Error:return self._send(409,{"error":"数据库冲突，未完成操作，请刷新后重试"})
if __name__=="__main__":
    init()
    print("恩万器材 V4 · "+str(app.PORT),flush=True)
    app.ThreadingHTTPServer(("127.0.0.1",app.PORT),Handler).serve_forever()
