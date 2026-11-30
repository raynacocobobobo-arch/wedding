"""恩万器材移动工作台。与原版 server.py v3.3.4 同目录运行。
不含业务数据、账号、口令；继续使用原有 SSO、SQLite、API 和二维码路径。
"""
import json
from html import escape
from urllib.parse import urlparse, unquote
import server as app

P = app.PREFIX
HTML = "text/html; charset=utf-8"
STYLE = """<style>
:root{--ink:#202d3c;--sub:#718096;--nav:#263b54;--accent:#365a7e;--line:#dfe5ec;--bg:#f3f5f8;--bar:74px}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}a{color:var(--accent);text-decoration:none}
header{position:sticky;top:0;z-index:5;display:flex;justify-content:space-between;align-items:center;gap:10px;background:#fff;padding:13px 18px;border-bottom:1px solid var(--line);font-size:17px;font-weight:650}header small{font-size:12px;font-weight:400;color:var(--sub)}header a{font-size:12px}
main{max-width:800px;margin:0 auto;padding:14px 16px 96px}.panel,.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px;margin:0 0 12px}.panel h2{font-size:17px;margin:0 0 8px}.hero{background:var(--nav);color:#fff;padding:22px}.hero h1{font-size:27px;margin:6px 0 12px}.hero p{color:#dce5ed}.eyebrow{font-size:11px;letter-spacing:1.5px;color:#bccbda}.sub,.muted{color:var(--sub);font-size:12px}.row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.spread{justify-content:space-between}
button,input,select{font:inherit;border-radius:8px;padding:10px 12px;border:1px solid var(--line);min-width:0}button{cursor:pointer;background:var(--accent);color:#fff;border:0;min-height:42px;font-weight:600}button:disabled{opacity:.55;cursor:not-allowed}button.light,button.ghost{background:#edf1f6;color:var(--nav)}.hero button{background:white;color:var(--nav)}.wide{width:100%}input,select{background:#fff;color:var(--ink)}.search{display:grid;grid-template-columns:1fr 1fr;gap:8px}.search input{grid-column:1/-1;width:100%}.search select{width:100%}
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.tile{min-height:92px;text-align:left;background:white;color:var(--ink);border:1px solid var(--line);padding:14px;border-radius:12px;display:flex;flex-direction:column;justify-content:space-between;gap:6px}.tile svg{color:var(--accent);width:25px;height:25px}.tile b{font-size:15px}.tile small{font-weight:400;color:var(--sub)}.item{padding:12px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.item:last-child{border:0}.name{font-size:16px;font-weight:650}.pill{font-size:12px;border-radius:6px;background:#e7f1eb;color:#2b694b;padding:3px 8px;white-space:nowrap}.pill.warn{background:#fbecd8;color:#97601a}.pill.bad{background:#fae6e5;color:#a23c3c}.metric{font-size:25px;font-weight:750}.message{white-space:pre-wrap}.hide,[hidden]{display:none!important}
.work-nav{display:flex;position:fixed;z-index:8;bottom:0;left:0;right:0;min-height:calc(var(--bar) + env(safe-area-inset-bottom,0px));padding:0 0 env(safe-area-inset-bottom,0px);background:#fff;border-top:1px solid var(--line);box-shadow:0 -3px 12px #263b5409}.work-nav button{flex:1;min-width:0;height:var(--bar);border:0;border-radius:0;background:none;color:var(--sub);display:flex;align-items:center;justify-content:center;flex-direction:column;gap:4px;padding:4px;font-size:12px;white-space:nowrap}.work-nav svg{width:23px;height:23px}.work-nav button.active{color:var(--accent);background:#eef3f8;box-shadow:inset 0 3px var(--accent)}
.work-nav button.active svg{stroke-width:2.3}.work-nav button{position:relative}.pending-count{position:absolute;top:8px;right:calc(50% - 26px);min-width:18px;background:#b53232;color:#fff;font-size:11px;padding:1px 4px;border-radius:10px;text-align:center}.work-admin #maintenance>.card{padding:8px;margin:12px 0 0}.work-admin #maintenance details{padding:6px 0}.work-admin .batch-tools button{min-height:36px}.work-admin .tabs{display:none!important}.work-admin main{max-width:1500px}.work-admin .card{overflow:auto}.work-admin .dialog{z-index:15}.dialog .box{max-height:88dvh;overflow:auto}.work-admin .portal-back-fab{display:none!important}.work-admin details summary{cursor:pointer;color:var(--accent);font-weight:600;padding:8px 0}.detail-row{display:none}.work-admin .row input,.work-admin .row select{min-width:0}.work-admin .row #kw{flex:1 0 100%}
@media(min-width:851px){.work-nav{top:50px;bottom:0;right:auto;width:190px;display:flex;flex-direction:column;justify-content:flex-start;padding:14px 8px;border-top:0;border-right:1px solid var(--line)}.work-nav button{height:54px;flex:0 0 54px;flex-direction:row;justify-content:flex-start;padding:0 12px;gap:12px;border-radius:8px;font-size:15px}.work-nav button.active{box-shadow:inset 3px 0 var(--accent)}main{margin-left:190px;padding:20px 24px}.work-staff main{max-width:850px}.work-admin main{max-width:none}.work-admin #assets .card{overflow-x:auto}}
@media(max-width:850px){header{padding:12px 14px}main{padding:12px 12px calc(var(--bar) + env(safe-area-inset-bottom,0px) + 16px)}.work-admin .card{overflow:visible}.work-admin .row input,.work-admin .row select{max-width:100%}.work-admin table,.work-admin tbody{display:block;width:100%}.work-admin table tr{display:grid;grid-template-columns:1fr 1fr;gap:7px;padding:12px 0;border-bottom:1px solid var(--line)}.work-admin table tr:first-child:has(th){display:none}.work-admin td{display:block;padding:0;border:0;min-width:0;overflow-wrap:anywhere;font-size:13px}.work-admin td:before{content:attr(data-label);display:block;color:var(--sub);font-size:11px}.work-admin td[data-label="名称"],.work-admin td[data-label="器材"]{font-size:16px;font-weight:650;grid-column:1/-1;grid-row:1}.work-admin td[data-label="操作"],.work-admin td[colspan],.work-admin td.detail-row{grid-column:1/-1}.work-admin tr:not(.expanded) td[data-extra="yes"]{display:none}.work-admin .batch-mode #assetsTbl tr td:first-child{display:block!important;grid-column:1/-1}.work-admin .batch-mode #assetsTbl tr td:first-child input{width:24px;height:24px}.work-admin td.detail-row{display:block}.work-admin td.detail-row button{width:100%;min-height:36px;font-size:12px}.work-admin td input,.work-admin td select{width:100%}.work-admin td button{min-height:36px;margin:2px}.work-admin #labelGrid{grid-template-columns:repeat(2,minmax(0,1fr))!important}.work-admin .dialog .box{width:94%}.work-admin #assets .card:nth-child(1){padding:12px 5px}.work-admin #assets .card:nth-child(1) .muted{font-size:11px}}
</style>"""
ICONS = """const glyphs={scan:'<path d="M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5"/><path d="M3 12h18"/>',loans:'<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 5V3m8 2V3M8 11h8m-8 4h5"/>',mine:'<path d="M6 3h9l4 4v14H6zM15 3v5h4M9 13h6m-6 4h6"/>',stock:'<path d="m3 7 9-4 9 4-9 4zM3 7v10l9 4 9-4V7M12 11v10"/>',pending:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',out:'<path d="M4 5h8v14H4zM9 12h12m-4-4 4 4-4 4"/>',txns:'<path d="M5 4h14v16H5zM8 8h8m-8 4h8m-8 4h5"/>',more:'<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>'};function ico(k){return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+(glyphs[k]||glyphs.more)+'</svg>'}function nav(items,fn){const el=document.querySelector('.work-nav');el.replaceChildren();items.forEach(([k,t])=>{let b=document.createElement('button');b.type='button';b.dataset.view=k;b.innerHTML=ico(k)+'<span>'+t+'</span>';b.addEventListener('click',()=>fn(k));el.append(b)})}function active(k){document.querySelectorAll('.work-nav button').forEach(b=>{let on=b.dataset.view===k;b.classList.toggle('active',on);if(on)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')})}"""
def e(x):
    return escape(str(x if x is not None else ""), quote=True)

def own_loans(user, aid=None):
    sql = """SELECT a.id,a.name,a.code,a.pos_code,a.location,a.unit,
      MIN(t.checkout_at) checkout_at,
      SUM(CAST(COALESCE(NULLIF(t.qty_out,''),'0') AS INTEGER)-CAST(COALESCE(NULLIF(t.qty_in,''),'0') AS INTEGER)) remaining
      FROM txns t JOIN people p ON p.id=t.person_id JOIN assets a ON a.id=t.asset_id
      WHERE p.name=? AND t.checkin_at=''"""
    if aid is not None:
        sql += " AND a.id=?"
    return app.q(sql + " GROUP BY a.id HAVING remaining>0 ORDER BY checkout_at DESC", (user,aid) if aid is not None else (user,))

def shell(title, user, body, js="", navigation=True):
    return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#263b54"><title>'+e(title)+'</title><link rel="manifest" href="'+P+'/manifest.json"><link rel="apple-touch-icon" href="'+P+'/apple-touch-icon.png">'+STYLE+'</head><body class="'+('work-staff' if navigation else '')+'"><header><span>'+e(title)+'</span><small>'+e(user)+' · <a href="/">工作台</a> · <a href="'+P+'/logout">退出</a></small></header><main'+('' if navigation else ' style="margin:0 auto;max-width:560px"')+'>'+body+'</main>'+('<nav class="work-nav" aria-label="主导航"></nav>' if navigation else '')+js+'</body></html>'

STAFF = """<section id="scan" data-screen><div class="panel hero"><div class="eyebrow">ENWAN · EQUIPMENT</div><h1>器材借还</h1><p>扫描实物标签，确认器材与归还位置。</p><input id="camera" type="file" accept="image/*" capture="environment" hidden><button id="photo" class="wide">扫描器材二维码</button><div id="scanmsg" class="message" aria-live="polite"></div></div><div class="panel"><h2>手动输入编号</h2><div class="row"><input id="code" style="flex:1" placeholder="器材编号"><button id="openCode">打开</button></div></div><div class="tiles"><button class="tile" data-go="loans"><b>我的借用</b><span id="loanCount" class="metric">—</span><small>当前待归还器材</small></button><button class="tile" data-go="mine"><b>我的申请</b><span id="reqCount" class="metric">—</span><small>待库管审核</small></button><button class="tile" data-go="stock"><b>库存查询</b><small>查找型号、数量、位置</small></button></div></section>
<section id="loans" data-screen hidden><div class="panel"><h2>我的借用</h2><p class="sub">归还时请扫描实物标签。</p><div id="loanList">读取中…</div></div></section>
<section id="mine" data-screen hidden><div class="panel"><h2>我的申请</h2><p class="sub">免审器材直接借出；普通器材待审核，归还须验货确认。</p><div id="reqList">读取中…</div></div></section>
<section id="stock" data-screen hidden><div class="panel"><h2>库存查询</h2><div class="search"><input id="kw" placeholder="名称 / 编号 / 型号 / 位置"><select id="cat"><option>全部</option></select><select id="wh"><option>全部</option></select></div><p class="sub">输入关键词或选择分类、库房。</p><div id="stockList"></div><button id="moreStock" class="light wide" hidden>查看更多</button></div></section>"""
STAFF_JS = """<script src="https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.js"></script><script>""" + ICONS + """
const P=__P__,by=k=>document.getElementById(k);let current='scan',stock=[],limit=20,seq=0;
function h(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
async function api(path,body){let r=await fetch(P+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});if(r.redirected){location.href=r.url;throw Error('请重新登录')}let d=await r.json();if(!r.ok||d.error)throw Error(d.error||'请求失败');return d}
function card(name,meta,extra,status,cls=''){return '<article class="item"><div class="row spread"><span class="name">'+h(name)+'</span><span class="pill '+cls+'">'+h(status)+'</span></div><div class="sub">'+h(meta)+'</div>'+extra+'</article>'}
function fail(id,err){by(id).textContent=err.message||'读取失败'}
async function loans(){try{let a=await api('/api/my-loans');by('loanCount').textContent=a.length;by('loanList').innerHTML=a.length?a.map(x=>card(x.name,x.code+' · '+(x.pos_code||x.location||'位置未登记'),'<p>待归还 '+h(x.remaining)+' '+h(x.unit||'件')+' · '+h(x.checkout_at)+'</p>','借用中','warn')).join(''):'当前没有待归还器材'}catch(err){fail('loanList',err)}}
async function requests(){try{let a=await api('/api/pending');by('reqCount').textContent=a.filter(x=>x.status==='pending').length;by('reqList').innerHTML=a.length?a.map(x=>card(x.asset_name,x.code+' · '+x.created_at,'<p>'+ (x.ptype==='out'?'借出':'归还')+' '+h(x.qty)+' 件'+(x.reason?' · '+h(x.reason):'')+'</p>'+(x.reviewer?'<p class="sub">审核人：'+h(x.reviewer)+' · '+h(x.reviewed_at||'')+'</p>':'')+(x.status==='pending'?'<button class="light" data-cancel="'+Number(x.id)+'">撤销申请</button>':''),({pending:'待审核',approved:'已通过',rejected:x.reason==='申请人撤销'?'已撤销':'已驳回'})[x.status]||x.status,x.status==='pending'?'warn':x.status==='rejected'?'bad':'')).join(''):'暂无申请'}catch(err){fail('reqList',err)}}
by('reqList').addEventListener('click',async ev=>{let id=ev.target.dataset.cancel;if(!id||!confirm('撤销申请？'))return;try{await api('/api/pending/cancel',{id:Number(id)});requests();loans()}catch(err){alert(err.message)}});
function renderStock(){by('stockList').innerHTML=stock.length?stock.slice(0,limit).map(x=>card(x.name,x.code+' · '+(x.warehouse||'')+' · '+(x.category||''),'<p>位置：'+h(x.pos_code||x.location||'未登记')+'</p><details><summary>查看详情</summary><p>规格：'+h(x.spec||'—')+' · 品牌：'+h(x.brand||'—')+'</p><p>总数：'+h(x.qty)+' · 在库：'+h(x.stock)+' · 借出或预占：'+h(x.out)+'</p><p>状态：'+h(x.status||'—')+' · '+(x.exempt?'借出免审':'借出需审核')+'</p><p>位置描述：'+h(x.location||'—')+'</p></details>','在库 '+x.stock+'/'+x.qty,Number(x.stock)>0?'':'warn')).join(''):'未找到器材';by('moreStock').hidden=stock.length<=limit}
async function search(){let n=++seq;limit=20;if(!by('kw').value.trim()&&by('cat').value==='全部'&&by('wh').value==='全部'){by('stockList').textContent='';by('moreStock').hidden=true;return}try{let a=await api('/api/assets?'+new URLSearchParams({kw:by('kw').value,cat:by('cat').value,wh:by('wh').value}));if(n===seq){stock=a;renderStock()}}catch(err){if(n===seq)fail('stockList',err)}}
by('kw').oninput=search;by('cat').onchange=search;by('wh').onchange=search;by('moreStock').onclick=()=>{limit+=20;renderStock()};
function go(k){if(!['scan','loans','mine','stock'].includes(k))k='scan';current=k;document.querySelectorAll('[data-screen]').forEach(x=>x.hidden=x.id!==k);active(k);window.scrollTo(0,0);if(k==='loans')loans();if(k==='mine')requests();if(k==='scan'){loans();requests()}}
nav([['scan','扫码'],['loans','借用'],['mine','申请'],['stock','库存']],k=>{location.hash=k;go(k)});document.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>{location.hash=b.dataset.go;go(b.dataset.go)});window.addEventListener('hashchange',()=>go(location.hash.slice(1)));
function openCode(v){if(!v.trim())return;let c=v.trim();try{let u=new URL(c,location.origin),m=u.pathname.match(/\\/a\\/([^/]+)\\/?$/);if(m)c=decodeURIComponent(m[1]);else if(c.includes('/')||c.includes('://'))throw Error('不是器材标签');location.href=P+'/a/'+encodeURIComponent(c)}catch(err){by('scanmsg').textContent=err.message}}
by('openCode').onclick=()=>openCode(by('code').value);by('code').addEventListener('keydown',ev=>{if(ev.key==='Enter')openCode(by('code').value)});by('photo').onclick=()=>by('camera').click();
by('camera').onchange=()=>{let f=by('camera').files[0];if(!f)return;let u=URL.createObjectURL(f),img=new Image();by('scanmsg').textContent='识别中…';img.onload=()=>{try{if(!window.jsQR)throw Error('扫码组件暂不可用，请手动输入编号');let c=document.createElement('canvas'),s=Math.min(1,1800/Math.max(img.width,img.height));c.width=Math.max(1,Math.round(img.width*s));c.height=Math.max(1,Math.round(img.height*s));let ctx=c.getContext('2d');ctx.drawImage(img,0,0,c.width,c.height);let d=ctx.getImageData(0,0,c.width,c.height),q=jsQR(d.data,d.width,d.height);if(!q)throw Error('未识别到二维码，请重新拍摄');openCode(q.data)}catch(err){by('scanmsg').textContent=err.message}finally{URL.revokeObjectURL(u);by('camera').value=''}};img.onerror=()=>{URL.revokeObjectURL(u);by('camera').value='';by('scanmsg').textContent='图片无法读取，请重拍'};img.src=u};
(async()=>{go(location.hash.slice(1));try{let [c,w]=await Promise.all([api('/api/categories'),api('/api/warehouses')]);c.forEach(x=>by('cat').add(new Option(x.name,x.name)));w.forEach(x=>by('wh').add(new Option(x.warehouse,x.warehouse)))}catch(err){fail('stockList',err)}})();
</script>"""

def staff_asset(code,user,readonly=False):
    rows=app.q("SELECT * FROM assets WHERE code=?",(code,))
    back='<a href="'+P+('/#assets">← 返回库存查询' if readonly else '/#scan">← 返回扫码工作台')+'</a>'
    if not rows:
        return shell("器材未找到",user,'<div class="panel">'+back+'<p>未找到该编号，请重新扫描。</p></div>',navigation=False)
    a=rows[0]; loans=[] if readonly else own_loans(user,a["id"]); remaining=int(loans[0]["remaining"]) if loans else 0
    stock=app._num(a["stock"],0); total=app._num(a["qty"],1)
    cats=app.q("SELECT is_consumable FROM categories WHERE name=?",(a["category"],))
    consumable=bool(cats and cats[0]["is_consumable"])
    pending={x["ptype"] for x in app.q("SELECT ptype FROM pending WHERE asset_id=? AND requester=? AND status='pending'",(a["id"],user))}
    def form(k,m,label):
        if k in pending:return '<p class="pill warn">已有待审核申请</p>'
        if m<=0:return ''
        return '<div class="panel"><h2>'+label+'</h2><label>数量（最多 '+str(m)+'）</label><input class="wide" id="'+k+'" type="number" min="1" max="'+str(m)+'" step="1" value="'+str(1 if k=="out" else m)+'"><button class="wide" data-action="'+k+'" style="margin-top:8px">'+label+'</button></div>'
    action=(form("out",stock,"确认借出" if a.get("exempt") else "申请借出") if a["status"]!="长期领用" and not consumable else "")+form("in",remaining,"申请归还")
    if consumable:action+='<p class="sub">耗材领用由库管办理。</p>'
    if readonly:action='<p class="sub">只读账号，仅可查看器材信息。</p>'
    body='<div class="panel">'+back+'<p class="sub">'+e(a["code"])+' · '+e(a.get("warehouse"))+' · '+e(a.get("category"))+'</p><h1 style="font-size:24px;margin:8px 0">'+e(a["name"])+'</h1><p class="sub">'+e(a.get("spec"))+' '+e(a.get("brand"))+' '+e(('SN: '+a['serial_no']) if a.get('serial_no') else '')+'</p><div class="row spread"><div><span class="sub">可用库存</span><div class="metric">'+str(stock)+'/'+str(total)+'</div></div><div><span class="sub">本人待归还</span><div class="metric">'+str(remaining)+'</div></div><span class="pill">'+e(a["status"])+'</span></div></div><div class="panel"><h2>归还位置</h2><span class="name">'+e(a.get("pos_code") or a.get("location") or "未登记")+'</span><p class="sub">'+e(a.get('location') or '')+'</p></div>'+action+'<p class="sub">'+("借出免审，归还仍需验货确认。" if a.get("exempt") else "借出申请预占库存；归还需库管验货确认。")+'</p><p id="result" aria-live="polite"></p>'
    if readonly:
        body=body.replace('<div><span class="sub">本人待归还</span><div class="metric">0</div></div>','')
    js="""<script>const P=__P__,A=__A__;document.querySelectorAll('[data-action]').forEach(b=>b.onclick=async()=>{let k=b.dataset.action,n=document.getElementById(k),q=Number(n.value),m=document.getElementById('result');if(!Number.isInteger(q)||q<1||q>Number(n.max)){m.textContent='请输入有效数量';return}if(!confirm(b.textContent+' '+q+' 件？'))return;document.querySelectorAll('[data-action]').forEach(x=>x.disabled=true);try{let r=await fetch(P+'/api/'+(k==='out'?'checkout':'checkin'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({asset_id:A,qty:q})});let d=await r.json();if(!r.ok||d.error)throw Error(d.error||'提交失败');m.textContent=d.msg||'提交成功';setTimeout(()=>location.href=P+'/#mine',1200)}catch(err){m.textContent=err.message;document.querySelectorAll('[data-action]').forEach(x=>x.disabled=false)}});</script>""".replace("__P__",json.dumps(P)).replace("__A__",str(a["id"]))
    return shell("器材详情" if readonly else "器材借还",user,body,'' if readonly else js,navigation=False)

ADMIN_JS = """<script>""" + ICONS + """
(function(){const role=__ROLE_JSON__,old=document.querySelector('.tabs'),main=document.querySelector('main'),by=k=>document.getElementById(k);const original={};old.querySelectorAll('button').forEach(b=>{const m=(b.getAttribute('onclick')||'').match(/tab\\('([^']+)'/);if(m)original[m[1]]=b});const extra=document.createElement('div');extra.id='morePage';extra.className='hide';extra.innerHTML='<div class="panel"><h2>管理工具</h2><div class="tiles" id="moreTiles"></div></div>';main.append(extra);const extras=role==='admin'?[['repair','维修管理'],['people','人员维护'],['labels','二维码标签'],['stocktake','月度盘点']]:[['repair','维修查询'],['people','人员查询'],['labels','二维码标签']];
extras.forEach(([k,t])=>{let b=document.createElement('button');b.className='tile';b.innerHTML=ico('more')+'<b>'+t+'</b>';b.addEventListener('click',()=>open(k));by('moreTiles').append(b)});
function open(k){if(k!=='assets'&&by('batchExit')&&!by('batchExit').closest('.batch-tools').hidden)by('batchExit').click();if(k==='more'){Array.from(main.children).forEach(x=>x.classList.add('hide'));extra.classList.remove('hide');active('more')}else if(original[k]){extra.classList.add('hide');original[k].click();active(['assets','pending','out','txns'].includes(k)?(k==='assets'?'stock':k):'more')}else return;window.scrollTo(0,0);if(location.hash.slice(1)!==k)history.replaceState(null,'','#'+k)}
const assets=by('assets'),toolbox=document.createElement('section');toolbox.className='panel';toolbox.innerHTML='<h2>台账与分类维护</h2><div id="maintenance"></div>';if(role==='admin'){extra.append(toolbox);const m=by('maintenance'),cards=assets.querySelectorAll(':scope > .card'),maint=cards[1]?.querySelector('details');if(maint){maint.open=true;maint.querySelector('summary')?.remove();m.append(maint);const del=maint.querySelector('button[onclick="bulkDelAssets()"]');if(del){del.remove();const b=document.createElement('button');b.className='light';b.textContent='批量选择与删除';b.onclick=()=>{open('assets');assets.classList.add('batch-mode');batch.hidden=false};maint.append(b)}}if(cards[2]){const c=cards[2];c.querySelector('details')?.setAttribute('open','');m.append(c)}const batch=document.createElement('div');batch.className='panel batch-tools';batch.hidden=true;batch.innerHTML='<div class="row"><strong>批量管理</strong><button type="button" class="light" id="batchAll">全选当前结果</button><button type="button" class="light" id="batchNone">取消全选</button><button type="button" class="red" id="batchDelete">删除选中</button><button type="button" class="light" id="batchExit">退出</button></div><p class="sub">删除会连同借用和维修记录一起清除，请谨慎操作。</p>';assets.insertBefore(batch,assets.lastElementChild);by('batchAll').onclick=()=>toggleAllAssets({checked:true});by('batchNone').onclick=()=>toggleAllAssets({checked:false});by('batchDelete').onclick=()=>bulkDelAssets();by('batchExit').onclick=()=>{toggleAllAssets({checked:false});batch.hidden=true;assets.classList.remove('batch-mode')};}else{assets.querySelectorAll(':scope > .card details').forEach(d=>d.hidden=true);const cards=assets.querySelectorAll(':scope > .card');if(cards[2])cards[2].hidden=true;}const menus=role==='admin'?[['stock','台账'],['pending','审核'],['out','在借'],['txns','记录'],['more','管理']]:[['stock','台账'],['out','在借'],['txns','记录'],['more','查询']];nav(menus,k=>open(k==='stock'?'assets':k));if(role==='admin'){const b=document.querySelector('.work-nav button[data-view="pending"]'),badge=document.createElement('span');badge.className='pending-count';badge.hidden=true;b.append(badge);async function refreshPending(){try{const rows=await api('/api/pending');if(!Array.isArray(rows))return;const n=rows.filter(x=>x.status==='pending').length;badge.textContent=n;badge.hidden=n===0;b.setAttribute('aria-label',n?'审核，'+n+'项待处理':'审核')}catch(e){badge.hidden=true}}const originalLoad=loadPendings;loadPendings=async function(){await originalLoad();await refreshPending()};refreshPending();window.addEventListener('focus',refreshPending);setInterval(refreshPending,60000);}
const summary={assetsTbl:['名称','编号','在库','位置','状态'],pendTbl:['类型','器材','申请人','数量','状态','操作'],outTbl:['器材','借用人','数量','应还'],txnTbl:['器材','人','借出','归还'],peopleTbl:['姓名'],repairTbl:['器材','名称','编号','状态']};
function compact(){main.querySelectorAll('table').forEach(t=>{let heads=[...t.querySelectorAll('tr:first-child th')].map(x=>x.textContent.trim());if(!heads.length)return;t.querySelectorAll('tr').forEach(r=>{let cells=[...r.children].filter(x=>x.tagName==='TD'&&!x.classList.contains('detail-row'));if(cells.length!==heads.length)return;let keys=summary[t.id];cells.forEach((c,i)=>{c.dataset.label=heads[i];if(keys&& !keys.includes(heads[i]))c.dataset.extra='yes'});if(keys&&cells.some(c=>c.dataset.extra==='yes')&&!r.querySelector('.detail-row')){let td=document.createElement('td');td.className='detail-row';let b=document.createElement('button');b.className='ghost';b.type='button';b.textContent='详情';b.addEventListener('click',()=>{let on=r.classList.toggle('expanded');b.textContent=on?'收起详情':'详情';b.setAttribute('aria-expanded',String(on))});td.append(b);r.append(td)}})})}
const observer=new MutationObserver(()=>{observer.disconnect();compact();observer.observe(main,{subtree:true,childList:true})});compact();observer.observe(main,{subtree:true,childList:true});let k=location.hash.slice(1);if(!original[k]&&k!=='more')k=location.pathname.endsWith('/labels')?'labels':'assets';if(role!=='admin'&&k==='pending')k='assets';open(k);
})();
</script>"""

def admin_page(role):
    page=app.PAGE.replace("__ROLE__",role)
    page=page.replace("<body>","<body class=\"work-admin\">",1)
    page=page.replace("<header>🎥 恩万器材出入库</header>",'<header><span>恩万 · '+("器材管理" if role=="admin" else "库存查询")+'</span><small><a href="/">工作台</a> · <a href="'+P+'/logout">退出</a></small></header>',1)
    page=page.replace('<button onclick="addAssetDlg()">','<details><summary>台账维护</summary><button onclick="addAssetDlg()">',1).replace('批量删除</button>\n </div>','批量删除</button></details>\n </div>',1)
    page=page.replace('<div class="row"><input id="newcat"','<details><summary>分类维护</summary><div class="row"><input id="newcat"',1).replace('<div id="catList" style="margin-top:6px"></div>','<div id="catList" style="margin-top:6px"></div></details>',1)
    if role=="viewer":
        page=page.replace('<summary>台账维护</summary>','<summary>台账查询工具</summary>')
    page=page.replace('</head>',STYLE+'</head>',1).replace('</body></html>','<nav class="work-nav" aria-label="主导航"></nav>'+ADMIN_JS.replace("__ROLE_JSON__",json.dumps(role))+'</body></html>',1)
    return page

class Handler(app.Handler):
    def do_GET(self):
        path=urlparse(self.path).path
        if path in ("/","/index","/admin","/api/my-loans","/labels") or path.startswith("/a/"):
            if not self._authed():return self._deny(path)
            role=self._role(); user=self._user()
            if role not in ("staff","admin","viewer"):return self._send(403,{"error":"无权限"})
            if path=="/api/my-loans":
                return self._send(200,own_loans(user)) if role=="staff" else self._send(403,{"error":"摄影师专用"})
            if path.startswith("/a/"):
                code=unquote(path.rsplit("/",1)[-1])
                if role=="staff":return self._send(200,staff_asset(code,user),HTML)
                if role=="viewer":return self._send(200,staff_asset(code,user,readonly=True),HTML)
                return self._send(200,app.asset_page(code,role,user).replace("管理后台","返回器材管理"),HTML)
            if role=="staff":
                if path in ("/admin","/labels"):return self._send(403,{"error":"需要库管权限"})
                return self._send(200,shell("恩万器材",user,STAFF,STAFF_JS.replace("__P__",json.dumps(P))),HTML)
            return self._send(200,admin_page(role),HTML)
        return super().do_GET()

    def _read_body(self):
        if hasattr(self,"_body_cache"):return self._body_cache
        return super()._read_body()

    def do_POST(self):
        if urlparse(self.path).path=="/api/checkin" and self._role()=="staff":
            self._body_cache=super()._read_body()
            try:
                body=self._body_cache
                aid=int(body.get("asset_id"))
                rows=own_loans(self._user(),aid)
                maximum=int(rows[0]["remaining"]) if rows else 0
                qty=int(body.get("qty",maximum))
                if qty<1 or qty>maximum:return self._send(400,{"error":"本人可归还数量为 "+str(maximum)})
                body["qty"]=qty
                return super().do_POST()
            except (ValueError,TypeError,AttributeError):
                return self._send(400,{"error":"无效归还数量"})
            finally:
                del self._body_cache
        return super().do_POST()

if __name__=="__main__":
    app.init_db()
    print("恩万器材移动工作台 127.0.0.1:"+str(app.PORT),flush=True)
    app.ThreadingHTTPServer(("127.0.0.1",app.PORT),Handler).serve_forever()
