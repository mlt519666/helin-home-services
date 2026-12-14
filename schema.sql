PRAGMA foreign_keys=ON;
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
