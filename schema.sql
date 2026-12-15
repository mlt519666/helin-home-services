PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS collections_log(oid INTEGER PRIMARY KEY REFERENCES orders,ref TEXT UNIQUE,amount INTEGER,actor TEXT,at INTEGER);
CREATE TABLE IF NOT EXISTS staff_imports(external_id TEXT PRIMARY KEY,worker INTEGER UNIQUE REFERENCES workers);

CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY,actor TEXT,oid INTEGER,recipient TEXT,state TEXT,expires INTEGER,status TEXT,service TEXT,UNIQUE(actor,oid));
CREATE TABLE IF NOT EXISTS dispatch_config(id INTEGER PRIMARY KEY,width INTEGER NOT NULL);
INSERT OR IGNORE INTO dispatch_config VALUES(1,3);
CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY,client TEXT,nonce TEXT,digest TEXT,payload TEXT,deadline INTEGER,state TEXT,width INTEGER,oid INTEGER UNIQUE REFERENCES orders, UNIQUE(client,nonce));
CREATE TABLE IF NOT EXISTS candidates(cid INTEGER REFERENCES calls,worker INTEGER REFERENCES workers,seq INTEGER,declined INTEGER, PRIMARY KEY(cid,worker));
CREATE INDEX IF NOT EXISTS invited_workers ON candidates(worker,declined,cid);
CREATE TABLE IF NOT EXISTS chat_images(mid INTEGER PRIMARY KEY REFERENCES messages,mime TEXT,content BLOB);

CREATE TABLE IF NOT EXISTS cities(name TEXT PRIMARY KEY, live INTEGER NOT NULL);
INSERT OR IGNORE INTO cities VALUES('杭州',1),('宁波',0);
CREATE TABLE IF NOT EXISTS services(name TEXT PRIMARY KEY,fee INTEGER,live INTEGER);
INSERT OR IGNORE INTO services VALUES('日常保洁',12900,1),('深度保洁',25900,1),('整理收纳',15900,1),('上门做饭',9900,1);
CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY,bridge INTEGER,timeout INTEGER,radius INTEGER);
INSERT OR IGNORE INTO settings VALUES(1,0,120,10);
CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY,name TEXT,kind TEXT,team TEXT,active INTEGER DEFAULT 1,secret TEXT,wx TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,account TEXT REFERENCES accounts,expires INTEGER);
CREATE TABLE IF NOT EXISTS workers(id INTEGER PRIMARY KEY,name TEXT,team TEXT,kind TEXT,skills TEXT,years INTEGER,rating REAL,km REAL,online INTEGER,verified INTEGER,
 city TEXT DEFAULT '杭州' REFERENCES cities,pet INTEGER DEFAULT 1,consent INTEGER DEFAULT 0,expires TEXT DEFAULT '2030-12-31',cert TEXT DEFAULT '样例资质',rev INTEGER DEFAULT 1,review TEXT DEFAULT '已通过');
INSERT OR IGNORE INTO workers(id,name,team,kind,skills,years,rating,km,online,verified) VALUES
(1,'林晓梅','青禾','应急','日常保洁,深度保洁',8,4.98,1.2,1,1),
(2,'陈玉芳','青禾','应急','日常保洁,整理收纳,上门做饭',6,4.96,2.1,1,1),
(3,'周秀英','春和','应急','日常保洁,上门做饭,深度保洁',10,4.93,3.6,1,1),
(4,'何丽','青禾','长期','日常保洁,整理收纳,深度保洁',9,4.97,1.8,1,1),
(5,'张兰','春和','长期','上门做饭,日常保洁',5,4.90,4.1,1,1);
INSERT OR IGNORE INTO accounts(id,name,kind,team) VALUES('user','顾客','user',''),('lead','青禾负责人','lead','青禾'),('admin','平台管理','admin','');
INSERT OR IGNORE INTO accounts(id,name,kind,team) SELECT id,name,'worker',team FROM workers;
CREATE TABLE IF NOT EXISTS rest(worker INTEGER REFERENCES workers,slot TEXT,PRIMARY KEY(worker,slot));
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,client TEXT REFERENCES accounts,worker INTEGER REFERENCES workers,
 service TEXT,mode TEXT,city TEXT,area TEXT,slot TEXT,fee INTEGER,state TEXT,contact TEXT,address TEXT,note TEXT,
 created INTEGER,deadline INTEGER,rev INTEGER DEFAULT 1,lat REAL,lng REAL);
CREATE INDEX IF NOT EXISTS order_owner ON orders(worker,state,client);
CREATE UNIQUE INDEX IF NOT EXISTS busy ON orders(worker,slot) WHERE state IN ('待接单','待上门','已到达','服务中','待审核','取消申请');
CREATE TABLE IF NOT EXISTS requests(client TEXT,nonce TEXT,digest TEXT,result TEXT,PRIMARY KEY(client,nonce));
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,oid INTEGER REFERENCES orders,author TEXT,body TEXT,at INTEGER);
CREATE TABLE IF NOT EXISTS receipts(oid INTEGER,actor TEXT,last INTEGER,PRIMARY KEY(oid,actor));
CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY,oid INTEGER REFERENCES orders,kind TEXT,cents INTEGER,at INTEGER,UNIQUE(oid,kind));
CREATE TABLE IF NOT EXISTS claims(oid INTEGER PRIMARY KEY REFERENCES orders,reason TEXT,decision TEXT,refund INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS media(id INTEGER PRIMARY KEY,oid INTEGER REFERENCES orders,owner TEXT,mime TEXT,content BLOB,rev INTEGER,at INTEGER);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor TEXT,action TEXT,detail TEXT,at INTEGER);
CREATE TABLE IF NOT EXISTS reallocations(parent INTEGER PRIMARY KEY REFERENCES orders,child INTEGER UNIQUE REFERENCES orders);
CREATE TABLE IF NOT EXISTS support(oid INTEGER PRIMARY KEY REFERENCES orders,at INTEGER,done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS payouts(oid INTEGER PRIMARY KEY REFERENCES orders,cents INTEGER,actor TEXT,at INTEGER);
CREATE TABLE IF NOT EXISTS prefs(oid INTEGER PRIMARY KEY REFERENCES orders,years INTEGER,budget INTEGER,pet INTEGER);
CREATE TABLE IF NOT EXISTS policy(team TEXT PRIMARY KEY,agency INTEGER,platform INTEGER);
CREATE TABLE IF NOT EXISTS catalog(service TEXT PRIMARY KEY,details TEXT,excluded TEXT,urgent INTEGER,discount INTEGER);
CREATE TABLE IF NOT EXISTS territories(worker INTEGER PRIMARY KEY,areas TEXT,lat REAL,lng REAL);
CREATE TABLE IF NOT EXISTS terms(oid INTEGER PRIMARY KEY REFERENCES orders,team TEXT,agency INTEGER,platform INTEGER,starts TEXT,ends TEXT,base INTEGER,extra INTEGER,discount INTEGER);
CREATE TABLE IF NOT EXISTS archived_plans(worker INTEGER,rev INTEGER,first TEXT,last TEXT,snapshot TEXT,PRIMARY KEY(worker,rev));
CREATE TABLE IF NOT EXISTS plans(worker INTEGER PRIMARY KEY REFERENCES workers,team TEXT,first TEXT,last TEXT,week TEXT,starts TEXT,ends TEXT,salary INTEGER,trial INTEGER,trialRate INTEGER,overtime INTEGER,rev INTEGER);
CREATE TABLE IF NOT EXISTS shifts(id INTEGER PRIMARY KEY,worker INTEGER REFERENCES workers,start TEXT,finish TEXT,status TEXT,actual INTEGER DEFAULT 0,extra INTEGER DEFAULT 0,note TEXT DEFAULT '',rev INTEGER DEFAULT 1,UNIQUE(worker,start));
CREATE INDEX IF NOT EXISTS by_shift ON shifts(worker,start,finish);
CREATE TABLE IF NOT EXISTS payroll(worker INTEGER,month TEXT,team TEXT,detail TEXT,total INTEGER,state TEXT,rev INTEGER,PRIMARY KEY(worker,month));
CREATE TABLE IF NOT EXISTS disputes(id INTEGER PRIMARY KEY,oid INTEGER REFERENCES orders,category TEXT,request TEXT,body TEXT,decision TEXT,amount INTEGER,reason TEXT,created INTEGER,closed INTEGER);
CREATE TABLE IF NOT EXISTS returns(id TEXT PRIMARY KEY,caseid INTEGER UNIQUE REFERENCES disputes,oid INTEGER REFERENCES orders,amount INTEGER,state TEXT,attempts INTEGER,at INTEGER);
CREATE TABLE IF NOT EXISTS credits(ref TEXT PRIMARY KEY REFERENCES returns,client TEXT,cents INTEGER,at INTEGER);
CREATE TABLE IF NOT EXISTS reversals(ref TEXT PRIMARY KEY REFERENCES returns,oid INTEGER,amount INTEGER,at INTEGER);
CREATE TABLE IF NOT EXISTS rework(parent INTEGER,child INTEGER PRIMARY KEY REFERENCES orders,caseid INTEGER UNIQUE);
CREATE TABLE IF NOT EXISTS settlements(oid INTEGER,party TEXT,cents INTEGER,rev INTEGER,PRIMARY KEY(oid,party));
CREATE TABLE IF NOT EXISTS certificates(worker INTEGER,rev INTEGER,document BLOB,mime TEXT,checkby TEXT,PRIMARY KEY(worker,rev));
CREATE TABLE IF NOT EXISTS saved(owner TEXT,oid INTEGER,rev INTEGER,body TEXT,PRIMARY KEY(owner,oid));
CREATE TABLE IF NOT EXISTS chatkeys(actor TEXT,nonce TEXT,oid INTEGER,body TEXT,PRIMARY KEY(actor,nonce));
CREATE TABLE IF NOT EXISTS parts(actor TEXT,oid INTEGER,rev INTEGER,nonce TEXT,idx INTEGER,total INTEGER,content BLOB,at INTEGER,PRIMARY KEY(actor,oid,rev,nonce,idx));
CREATE TABLE IF NOT EXISTS assembled(actor TEXT,oid INTEGER,rev INTEGER,nonce TEXT,file INTEGER REFERENCES media ON DELETE CASCADE,PRIMARY KEY(actor,oid,rev,nonce));
DROP INDEX IF EXISTS busy;
CREATE INDEX IF NOT EXISTS slot_lookup ON orders(worker,slot,state);
CREATE TRIGGER IF NOT EXISTS exclusive_assignment BEFORE INSERT ON terms
WHEN EXISTS(SELECT 1 FROM orders prior JOIN terms t ON prior.id=t.oid JOIN orders current ON current.id=NEW.oid
WHERE prior.worker=current.worker AND prior.id<>current.id AND prior.state IN ('待接单','待上门','已到达','服务中','待审核','取消申请')
AND t.starts<NEW.ends AND t.ends>NEW.starts)
BEGIN SELECT RAISE(ABORT,'overlap'); END;
CREATE TABLE IF NOT EXISTS credentials(actor TEXT PRIMARY KEY REFERENCES accounts,username TEXT NOT NULL UNIQUE,salt BLOB NOT NULL,digest BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS invitations(actor TEXT PRIMARY KEY REFERENCES accounts,expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS message_cursor ON messages(oid,id);
CREATE INDEX IF NOT EXISTS ledger_order ON ledger(oid,id);
CREATE INDEX IF NOT EXISTS media_order ON media(oid,rev);
CREATE INDEX IF NOT EXISTS client_order ON orders(client,id);
CREATE INDEX IF NOT EXISTS pending_expiry ON orders(deadline) WHERE state='待接单' AND deadline>0;
CREATE INDEX IF NOT EXISTS claim_lookup ON disputes(oid,id);
CREATE INDEX IF NOT EXISTS refund_lookup ON returns(oid);
CREATE INDEX IF NOT EXISTS rework_parent ON rework(parent);
CREATE INDEX IF NOT EXISTS booking_org ON terms(team,oid);
CREATE INDEX IF NOT EXISTS session_actor ON sessions(account);
CREATE TABLE IF NOT EXISTS ratings(oid INTEGER PRIMARY KEY REFERENCES orders,stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5),comment TEXT,created INTEGER);
CREATE INDEX IF NOT EXISTS bookings_by_worker_service ON orders(worker,service,state);

CREATE TRIGGER IF NOT EXISTS notice_state AFTER UPDATE OF state ON orders WHEN OLD.state<>NEW.state
BEGIN UPDATE notices SET state='pending',status=NEW.state,service=NEW.service WHERE oid=NEW.id AND state='armed'; END;
CREATE TRIGGER IF NOT EXISTS notice_reset AFTER UPDATE OF wx,active ON accounts WHEN NEW.wx IS NULL OR NEW.active=0
BEGIN DELETE FROM notices WHERE actor=NEW.id; END;
