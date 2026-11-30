"""Isolated V4 regression tests; no real asset or staff information."""
import base64, datetime, json, os, sqlite3, sys, tempfile, threading, types, unittest
from concurrent.futures import ThreadPoolExecutor

tmp=tempfile.TemporaryDirectory()
path=os.path.join(tmp.name,"fixture.db")
def db():
    c=sqlite3.connect(path,timeout=10);c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON");return c
app=types.ModuleType("server");app.db=db;app.PREFIX="/qicai";app._num=lambda v,d=1:int(v) if str(v).isdigit() else d
def schema():
    with db() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS assets(id INTEGER PRIMARY KEY,code TEXT UNIQUE,name TEXT,qty TEXT,stock INTEGER,status TEXT,exempt INTEGER DEFAULT 0,category TEXT,warehouse TEXT,location TEXT,pos_code TEXT,holder TEXT,spec TEXT,serial_no TEXT,brand TEXT,repair_note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS categories(name TEXT PRIMARY KEY,is_consumable INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS people(id INTEGER PRIMARY KEY,name TEXT);
CREATE TABLE IF NOT EXISTS txns(id INTEGER PRIMARY KEY,asset_id INTEGER REFERENCES assets(id),person_id INTEGER REFERENCES people(id),checkout_at TEXT DEFAULT (datetime('now','localtime')),due_at TEXT DEFAULT '',checkin_at TEXT DEFAULT '',note TEXT DEFAULT '',op_out TEXT DEFAULT '',op_in TEXT DEFAULT '',qty_out TEXT DEFAULT '',qty_in TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS pending(id INTEGER PRIMARY KEY,ptype TEXT,asset_id INTEGER REFERENCES assets(id),person_id INTEGER REFERENCES people(id),qty INTEGER,requester TEXT,status TEXT,reviewer TEXT DEFAULT '',reason TEXT DEFAULT '',note TEXT DEFAULT '',created_at TEXT DEFAULT (datetime('now','localtime')),reviewed_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS ops(id INTEGER PRIMARY KEY,username TEXT,action TEXT,asset_code TEXT,detail TEXT);
CREATE TABLE IF NOT EXISTS repairs(id INTEGER PRIMARY KEY,asset_id INTEGER REFERENCES assets(id),repair_note TEXT,founder TEXT,handle_status TEXT,fixed_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS stocktakes(id INTEGER PRIMARY KEY,check_date TEXT,warehouse TEXT,asset_id INTEGER,code TEXT,name TEXT,ledger_status TEXT,actual_result TEXT,diff_note TEXT,handler TEXT);
CREATE TABLE IF NOT EXISTS consume_txns(id INTEGER PRIMARY KEY,asset_id INTEGER,qty INTEGER,person TEXT,used_for TEXT,note TEXT);""")
app.init_db=schema
sys.modules["server"]=app
ui=types.ModuleType("ui_upgrade");ui.Handler=type("Handler",(),{});sys.modules["ui_upgrade"]=ui
import workflow_v4 as w
D="2099-01-01 23:59"
def tx(fn,*args):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        return fn(c,*args)
def out(a=1,q=1):return {"asset_id":a,"qty":q,"due_at":D}
def val(sql,args=()):
    with db() as c:return c.execute(sql,args).fetchone()[0]
class TestV4(unittest.TestCase):
    def setUp(self):
        w.init()
        with db() as c:
            for t in ("v4_batches","v4_inspections","stocktakes","repairs","pending","txns","ops","assets","people","categories"):
                c.execute("DELETE FROM "+t)
            c.execute("INSERT INTO categories VALUES('camera',0)")
            c.executemany("INSERT INTO assets(id,code,name,qty,stock,status,exempt,category,warehouse) VALUES(?,?,?,?,?,?,?,?,?)",[(1,"T1","Fixture A","2",2,"正常",0,"camera","test"),(2,"T2","Fixture B","1",1,"正常",1,"camera","test"),(3,"T3","Fixture C","1",1,"故障，无法读取",0,"camera","test")])
            c.executemany("INSERT INTO people VALUES(?,?)",[(1,"test-user"),(2,"test-other")])
    def test_migration_idempotent(self):
        w.init();w.init();self.assertEqual(val("SELECT COUNT(*) FROM assets"),3)
    def test_due_and_reserve(self):
        p=tx(w.operate,"staff","test-user","out",out())["pending"]
        self.assertEqual(val("SELECT stock FROM assets WHERE id=1"),1)
        self.assertEqual(val("SELECT due_at FROM pending WHERE id=?",(p,)),D)
        with db() as c:
            a=w.assets(c,{},"admin");x=next(x for x in a if x["id"]==1);self.assertEqual((x["out"],x["reserved"]),(0,1))
        tx(w.review,"admin","test-manager",{"id":p,"action":"approve"})
        self.assertEqual(val("SELECT due_at FROM txns"),D)
        self.assertEqual(val("SELECT stock FROM assets WHERE id=1"),1)
    def test_duplicate_and_cancel(self):
        p=tx(w.operate,"staff","test-user","out",out())["pending"]
        with self.assertRaises(w.Invalid):tx(w.operate,"staff","test-user","out",out())
        with self.assertRaises(w.Invalid):tx(w.review,"staff","test-other",{"id":p},True)
        tx(w.review,"staff","test-user",{"id":p},True)
        self.assertEqual(val("SELECT stock FROM assets WHERE id=1"),2)
    def test_exempt_and_own_return(self):
        tx(w.operate,"staff","test-user","out",out(2))
        with self.assertRaises(w.Invalid):tx(w.operate,"staff","test-other","in",{"asset_id":2,"qty":1})
        p=tx(w.operate,"staff","test-user","in",{"asset_id":2,"qty":1})["pending"]
        with self.assertRaises(w.Invalid):tx(w.review,"admin","test-manager",{"id":p,"action":"approve"})
        tx(w.review,"admin","test-manager",{"id":p,"action":"approve","inspection":"完好"})
        self.assertEqual(val("SELECT stock FROM assets WHERE id=2"),1)
        self.assertEqual(val("SELECT COUNT(*) FROM v4_inspections"),1)
    def test_abnormal_return(self):
        tx(w.operate,"staff","test-user","out",out(2));p=tx(w.operate,"staff","test-user","in",{"asset_id":2,"qty":1})["pending"]
        with self.assertRaises(w.Invalid):tx(w.review,"admin","test-manager",{"id":p,"action":"approve","inspection":"损坏","inspection_note":"fixture"})
        photo="data:image/jpeg;base64,"+base64.b64encode(b"\xff\xd8\xff\xe0").decode()
        tx(w.review,"admin","test-manager",{"id":p,"action":"approve","inspection":"损坏","inspection_note":"fixture","photo":photo})
        self.assertEqual(val("SELECT availability FROM assets WHERE id=2"),"paused")
        self.assertEqual(val("SELECT COUNT(*) FROM repairs"),1)
        with self.assertRaises(w.Invalid):tx(w.operate,"staff","test-other","out",out(2))
        tx(w.availability,"test-manager",[2],"active")
        self.assertNotEqual(val("SELECT fixed_at FROM repairs"),"")
    def test_archive_preserves_history(self):
        tx(w.operate,"staff","test-user","out",out(2))
        with self.assertRaises(w.Invalid):tx(w.availability,"test-manager",[2],"archived")
        tx(w.operate,"admin","test-manager","in",{"asset_id":2,"qty":1,"person_id":1})
        tx(w.availability,"test-manager",[2],"archived")
        self.assertEqual(val("SELECT COUNT(*) FROM txns"),1)
        with db() as c:self.assertFalse(any(a["id"]==2 for a in w.assets(c,{},"staff")))
        tx(w.availability,"test-manager",[2],"active")
        self.assertEqual(val("SELECT COUNT(*) FROM txns"),1)
    def test_fault_blocked(self):
        with self.assertRaises(w.Invalid):tx(w.operate,"staff","test-user","out",out(3))
    def test_atomic_batch_rollback(self):
        def batch(c):
            w.operate(c,"staff","test-user","out",out())
            w.operate(c,"staff","test-user","out",out(3))
        with self.assertRaises(w.Invalid):tx(batch)
        self.assertEqual(val("SELECT stock FROM assets WHERE id=1"),2)
        self.assertEqual(val("SELECT COUNT(*) FROM pending"),0)
    def test_concurrency_last_item(self):
        barrier=threading.Barrier(2)
        def f(user):
            barrier.wait()
            try:tx(w.operate,"staff",user,"out",out(2));return True
            except w.Invalid:return False
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(f,["test-user","test-other"]))
        self.assertEqual(sum(results),1);self.assertEqual(val("SELECT stock FROM assets WHERE id=2"),0)
    def test_partial_return(self):
        p=tx(w.operate,"staff","test-user","out",out(1,2))["pending"];tx(w.review,"admin","test-manager",{"id":p,"action":"approve"})
        tx(w.operate,"admin","test-manager","in",{"asset_id":1,"qty":1,"person_id":1})
        with db() as c:self.assertEqual(w.open_qty(c,1,1),1)
        self.assertEqual(val("SELECT stock FROM assets WHERE id=1"),1)
    def test_count_only_explicit(self):
        b={"warehouse":"test","check_date":"2026-11-30","items":[{"asset_id":1,"actual_result":"在库"}]}
        tx(w.save_count,"test-manager",b)
        self.assertEqual(val("SELECT COUNT(*) FROM stocktakes"),1)
        self.assertEqual(val("SELECT COUNT(*) FROM stocktakes WHERE asset_id=2"),0)
        b["items"]=[{"asset_id":2,"actual_result":"缺失"}]
        with self.assertRaises(w.Invalid):tx(w.save_count,"test-manager",b)
    def test_viewer_no_write(self):
        with self.assertRaises(w.Invalid):tx(w.operate,"viewer","test-other","out",out())
    def test_due_required(self):
        with self.assertRaises(w.Invalid):tx(w.operate,"staff","test-user","out",{"asset_id":1,"qty":1})
if __name__=="__main__":unittest.main(verbosity=2)
