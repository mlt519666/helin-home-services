import sqlite3, time, os, hashlib, json, secrets
from contextlib import contextmanager
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from intelligence import extract, rank

ROOT = Path(__file__).resolve().parent
DB = os.getenv("DEMO_DB", str(ROOT / "helin-v2.db"))
DEMO = os.getenv("HELIN_DEMO", "1") == "1"
PERIODS = ["上午", "下午", "晚上"]
BUSY = "('待接单','待上门','已到达','服务中','待审核','取消申请')"


def now():
    return int(time.time())


def local():
    return datetime.fromtimestamp(now(), timezone(timedelta(hours=8)))


def day():
    return local().date()


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


class Reject(Exception):
    def __init__(self, msg, status=400):
        super().__init__(msg)
        self.status = status


def check(ok, msg="请检查输入", status=400):
    if not ok:
        raise Reject(msg, status)


def number(x, a, b):
    check(type(x) == int and a <= x <= b, "数值超出范围")
    return x


def string(x, n=100, required=True):
    check(
        isinstance(x, str) and len(x) <= n and (not required or x.strip()),
        "请填写有效内容",
    )
    return x.strip()


def setup():
    with session() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS profile(id INTEGER PRIMARY KEY,demo INTEGER)"
        )
        c.execute("INSERT OR IGNORE INTO profile VALUES(1,?)", (int(DEMO),))
        check(
            c.execute("SELECT demo FROM profile WHERE id=1").fetchone()[0] == int(DEMO),
            "请为不同运行模式指定独立 DEMO_DB 文件",
        )
        sql = (ROOT / "schema.sql").read_text(encoding="utf8")
        if not DEMO:
            sql = (
                sql[: sql.index("INSERT OR IGNORE INTO workers")]
                + sql[sql.index("CREATE TABLE IF NOT EXISTS rest") :]
            )
            sql += "INSERT OR IGNORE INTO accounts(id,name,kind,team) VALUES('admin','平台管理','admin','');"
        c.executescript(sql)
        if not DEMO and os.getenv("HELIN_ADMIN"):
            check(len(os.environ["HELIN_ADMIN"]) >= 24, "管理密钥至少 24 位")
            c.execute(
                "UPDATE accounts SET secret=? WHERE id='admin'",
                (sha(os.environ["HELIN_ADMIN"]),),
            )


@contextmanager
def session():
    db = sqlite3.connect(DB, timeout=8)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def many(c, sql, *args):
    return [dict(x) for x in c.execute(sql, args)]


def get(c, sql, *args):
    r = c.execute(sql, args).fetchone()
    return dict(r) if r else {}


def log(c, actor, op, detail):
    c.execute("INSERT INTO audit VALUES(NULL,?,?,?,?)", (actor, op, str(detail), now()))


def message(c, oid, actor, text):
    c.execute("INSERT INTO messages VALUES(NULL,?,?,?,?)", (oid, actor, text, now()))


def expire(c):
    for r in many(
        c,
        "SELECT id FROM orders WHERE state='待接单' AND deadline>0 AND deadline<=?",
        now(),
    ):
        c.execute("UPDATE orders SET state='已超时',rev=rev+1 WHERE id=?", (r["id"],))
        message(c, r["id"], "系统", "应急邀请超时，已释放档期，可重新选择人员")


def staff(c, a):
    where = {"admin": "1", "lead": "w.team=:team", "worker": "w.id=:id", "user": "0"}[
        a["kind"]
    ]
    rows = [
        dict(w)
        for w in c.execute(
            "SELECT w.*,a.active FROM workers w JOIN accounts a ON a.id=CAST(w.id AS TEXT) WHERE "
            + where,
            a,
        )
    ]
    for w in rows:
        w["rest"] = [
            x[0] for x in c.execute("SELECT slot FROM rest WHERE worker=?", (w["id"],))
        ]
    return rows


def allowed(a, o):
    return o and (
        a["kind"] == "admin"
        or a["id"] == o["client"]
        or a["id"] == str(o["worker"])
        or a["kind"] == "lead"
        and o["team"] == a["team"]
    )


JOIN = "SELECT o.*,w.name,w.team FROM orders o JOIN workers w ON w.id=o.worker "


def order(c, a, i):
    o = get(c, JOIN + "WHERE o.id=?", number(i, 1, 10**10))
    check(allowed(a, o), "无此订单权限", 403)
    return o


def slots(d):
    first = date.fromisoformat(string(d.get("day"), 10))
    p = d.get("period")
    check(p in PERIODS and d.get("mode") in ("应急", "长期"), "请选时段与用工类型")
    n = number(d.get("count", 1), 1, 31 if d["mode"] == "长期" else 1)
    step = d.get("step", 7)
    check(step in (1, 7))
    check(first >= day() and first <= day() + timedelta(days=365), "预约日期无效")
    check(first != day() or local().hour < [12, 18, 22][PERIODS.index(p)], "该时段已过")
    return [(first + timedelta(days=i * step)).isoformat() + p for i in range(n)]


def matches(c, d):
    times = slots(d)
    cfg = get(c, "SELECT * FROM settings")
    city = string(d.get("city"))
    check(
        get(c, "SELECT live FROM cities WHERE name=?", city).get("live"),
        "该城市暂停服务",
    )
    service = get(
        c, "SELECT * FROM services WHERE name=? AND live", string(d.get("service"))
    )
    check(service, "服务未上架")
    years = number(d.get("years", 0), 0, 80)
    limit = number(d.get("budget", 0), 0, 999999) * 100
    res = []
    for w in many(
        c,
        "SELECT w.* FROM workers w JOIN accounts a ON a.id=CAST(w.id AS TEXT) WHERE w.online AND w.verified AND a.active AND w.city=?",
        city,
    ):
        if (
            service["name"] not in w["skills"].split(",")
            or w["years"] < years
            or w["km"] > cfg["radius"]
        ):
            continue
        if limit and service["fee"] > limit or d.get("pet") and not w["pet"]:
            continue
        if w["kind"] != d["mode"] and not (
            w["kind"] == "长期" and w["consent"] and cfg["bridge"]
        ):
            continue
        if w["expires"] < times[-1][:10]:
            continue
        occupied = {
            r[0]
            for r in c.execute(
                f"SELECT slot FROM orders WHERE worker=? AND state IN {BUSY} UNION SELECT slot FROM rest WHERE worker=?",
                (w["id"], w["id"]),
            )
        }
        if occupied.intersection(times):
            continue
        w.pop("cert")
        res.append(w | rank(w) | dict(fee=service["fee"], times=times))
    return sorted(res, key=lambda x: (-x["score"], x["id"]))


def chain(c, i):
    return many(
        c,
        "WITH RECURSIVE history(id) AS (SELECT ? UNION SELECT parent FROM reallocations JOIN history ON child=history.id) SELECT id FROM history",
        i,
    )


def book(c, a, d):
    check(a["kind"] == "user", "无预约权限", 403)
    key = string(d.get("key"), 96)
    check(len(key) >= 8)
    digest = sha(json.dumps(d, sort_keys=True))
    old = get(c, "SELECT * FROM requests WHERE client=? AND nonce=?", a["id"], key)
    if old:
        check(old["digest"] == digest, "同一请求内容变化", 409)
        return json.loads(old["result"])
    parent = d.get("parent")
    if parent:
        prev = order(c, a, parent)
        check(
            prev["state"] in ("已超时", "已拒单") and prev["mode"] == "应急",
            "原单不能改派",
        )
        check(
            not get(c, "SELECT child FROM reallocations WHERE parent=?", parent),
            "已有改派订单",
            409,
        )
        check(
            d["mode"] == "应急"
            and prev["service"] == d.get("service")
            and d["worker"] != prev["worker"],
            "请换一位员工",
        )
        check(len(chain(c, parent)) < 3, "已达三次邀请，请联系平台")
    w = next((w for w in matches(c, d) if w["id"] == d.get("worker")), None)
    check(w and w["fee"] == d.get("fee"), "档期、资格或价格变化，请重新匹配", 409)
    addr = string(d.get("address"), 150)
    contact = string(d.get("contact"), 60)
    note = string(d.get("note", ""), 300, False)
    deadline = (
        now() + get(c, "SELECT timeout FROM settings")["timeout"]
        if d["mode"] == "应急"
        else 0
    )
    lat, lng = d.get("lat"), d.get("lng")
    if lat != None or lng != None:
        check(
            all(
                type(x) in (float, int) and abs(x) <= m
                for x, m in [(lat, 90), (lng, 180)]
            )
        )
    ids = []
    for t in w["times"]:
        i = c.execute(
            "INSERT INTO orders(client,worker,service,mode,city,area,slot,fee,state,contact,address,note,created,deadline,lat,lng) VALUES(?,?,?,?,?,?,?,?,'待接单',?,?,?,?,?,?,?)",
            (
                a["id"],
                w["id"],
                d["service"],
                d["mode"],
                d["city"],
                string(d.get("area"), 40),
                t,
                w["fee"],
                contact,
                addr,
                note,
                now(),
                deadline,
                lat,
                lng,
            ),
        ).lastrowid
        c.execute(
            "INSERT INTO prefs VALUES(?,?,?,?)",
            (i, d.get("years", 0), d.get("budget", 0), int(bool(d.get("pet")))),
        )
        if parent:
            c.execute("INSERT INTO reallocations VALUES(?,?)", (parent, i))
            message(c, parent, "系统", "已改派至 #" + str(i))
        ids.append(i)
        message(c, i, "系统", "已向" + w["name"] + "发出邀请")
    result = dict(id=ids[0], ids=ids)
    c.execute(
        "INSERT INTO requests VALUES(?,?,?,?)",
        (a["id"], key, digest, json.dumps(result)),
    )
    return result


OPS = {
    "user": {"待接单": ["取消"], "待上门": ["申请取消"], "已完成": ["申诉"]},
    "worker": {
        "待接单": ["接单", "拒单"],
        "待上门": ["到达"],
        "已到达": ["开工"],
        "服务中": ["完工"],
    },
    "admin": {
        "待审核": ["通过", "退回"],
        "售后中": ["受理"],
        "处理中": ["办结"],
        "取消申请": ["同意取消", "驳回取消"],
    },
    "lead": {},
}
AFTER = dict(
    接单="待上门",
    拒单="已拒单",
    取消="已取消",
    申请取消="取消申请",
    同意取消="已取消",
    驳回取消="待上门",
    到达="已到达",
    开工="服务中",
    完工="待审核",
    退回="服务中",
    通过="已完成",
    申诉="售后中",
    受理="处理中",
    办结="已办结",
)


def change(c, a, op, d):
    o = order(c, a, d.get("id"))
    i = o["id"]
    actor = a["id"]
    if op == "read":
        last = number(d.get("last"), 1, 10**10)
        check(
            get(c, "SELECT id FROM messages WHERE oid=? AND id=?", i, last),
            "消息位置已变化",
        )
        c.execute(
            "INSERT INTO receipts VALUES(?,?,?) ON CONFLICT(oid,actor) DO UPDATE SET last=max(last,excluded.last)",
            (i, actor, last),
        )
        return {}
    body = string(
        d.get("body", ""),
        300,
        op in ("chat", "退回", "申诉", "办结", "申请取消", "驳回取消", "完工"),
    )
    if op == "chat":
        message(c, i, actor, body)
        return {}
    check(op in AFTER)
    check(o["rev"] == d.get("rev"), "版本变化，请刷新", 409)
    check(op in OPS[a["kind"]].get(o["state"], []), "无权限或状态变化", 403)
    if op == "接单":
        w = get(c, "SELECT * FROM workers WHERE id=?", o["worker"])
        check(w["verified"] and w["expires"] >= o["slot"][:10], "资质已失效")
        check(not o["deadline"] or now() < o["deadline"], "邀请已超时", 409)
    if op == "完工":
        check(
            get(
                c,
                "SELECT id FROM media WHERE oid=? AND owner=? AND rev=?",
                i,
                actor,
                o["rev"],
            ),
            "请先上传本次完工照片或视频",
        )
    if op == "通过":
        c.execute("INSERT INTO ledger VALUES(NULL,?,'收入',?,?)", (i, o["fee"], now()))
    if op == "申诉":
        c.execute("INSERT INTO claims(oid,reason) VALUES(?,?)", (i, body))
    if op == "办结":
        refund = number(d.get("refund", 0), 0, o["fee"])
        c.execute(
            "UPDATE claims SET decision=?,refund=? WHERE oid=?", (body, refund, i)
        )
        if refund:
            c.execute(
                "INSERT INTO ledger VALUES(NULL,?,'冲正',?,?)", (i, -refund, now())
            )
        body += f" · 冲正 ¥{refund / 100:.2f}"
    c.execute("UPDATE orders SET state=?,rev=rev+1 WHERE id=?", (AFTER[op], i))
    message(c, i, actor, "【" + op + "】" + body)
    log(c, actor, op, i)
    return {}
