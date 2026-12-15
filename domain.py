import sqlite3, time, os, hashlib, json, secrets
from contextlib import contextmanager
from contextvars import ContextVar

trial_path = ContextVar("trial_path", default=None)
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from intelligence import extract, personalized

ROOT = Path(__file__).resolve().parent
DB = os.getenv("DEMO_DB", str(ROOT / "helin-v4.db"))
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
        c.execute("PRAGMA journal_mode=WAL")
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
        import scheduling

        scheduling.migrate(c)
        if not DEMO and os.getenv("HELIN_ADMIN"):
            check(len(os.environ["HELIN_ADMIN"]) >= 24, "管理密钥至少 24 位")
            if not get(
                c, "SELECT actor FROM credentials WHERE actor='admin'"
            ) and not get(c, "SELECT actor FROM invitations WHERE actor='admin'"):
                import access

                access.invite(c, "admin", os.environ["HELIN_ADMIN"])
        c.execute(
            "CREATE TABLE IF NOT EXISTS snapshot_key(id INTEGER PRIMARY KEY,rev INTEGER)"
        )
        c.execute("INSERT OR IGNORE INTO snapshot_key VALUES(1,0)")
        for table in "collections_log calls candidates dispatch_config chat_images ratings accounts credentials workers orders terms messages receipts plans shifts payroll settings services cities policy certificates territories catalog ledger payouts settlements claims disputes returns credits rework media prefs support saved audit rest".split():
            for op in ["INSERT", "UPDATE", "DELETE"]:
                c.execute(
                    f"CREATE TRIGGER IF NOT EXISTS bump_{table}_{op} AFTER {op} ON {table} BEGIN UPDATE snapshot_key SET rev=rev+1; END"
                )


@contextmanager
def session():
    db = sqlite3.connect(trial_path.get() or DB, timeout=8)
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
    c.execute(
        "UPDATE calls SET state='已超时' WHERE state='呼叫中' AND deadline<=?", (now(),)
    )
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
    index = {w["id"]: w for w in rows}
    for w in rows:
        w["rest"] = []
    if rows:
        for row in c.execute(
            "SELECT r.* FROM rest r JOIN workers w ON w.id=r.worker WHERE " + where, a
        ):
            index[row["worker"]]["rest"].append(row["slot"])
    return rows


def allowed(a, o):
    return o and (
        a["kind"] == "admin"
        or a["id"] == o["client"]
        or a["id"] == str(o["worker"])
        or a["kind"] == "lead"
        and o["team"] == a["team"]
    )


JOIN = "SELECT o.*,w.name,coalesce(t.team,w.team) team FROM orders o JOIN workers w ON w.id=o.worker LEFT JOIN terms t ON t.oid=o.id "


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
    check(type(step) == int and step in (1, 7))
    check(first >= day() and first <= day() + timedelta(days=365), "预约日期无效")
    check(first != day() or local().hour < [12, 18, 22][PERIODS.index(p)], "该时段已过")
    if d.get("until") and d["mode"] == "长期":
        end = date.fromisoformat(string(d["until"], 10))
        week = string(d.get("week"), 7)
        check(
            set(week) <= set("1234567") and 0 <= (end - first).days <= 365,
            "请检查周几与截止日",
        )
        result = [
            dt.isoformat() + p
            for dt in (first + timedelta(days=j) for j in range((end - first).days + 1))
            if str(dt.isoweekday()) in week
        ]
        check(0 < len(result) <= 180, "请选择 1 到 180 个班次")
        return result
    return [(first + timedelta(days=i * step)).isoformat() + p for i in range(n)]


def matches(c, d, client=None):
    import scheduling as sch

    times = slots(d)
    windows = [
        sch.interval(t, d.get("start", ""), d.get("minutes", 120)) for t in times
    ]
    if not d.get("start") and windows[0][0] < local().isoformat()[:16]:
        soon = local() + timedelta(minutes=1)
        check(soon.hour < [12, 18, 22][PERIODS.index(d["period"])], "请改选下一时段")
        windows[0] = sch.interval(
            times[0], soon.strftime("%H:%M"), d.get("minutes", 120)
        )
    if d.get("start"):
        hh = int(d["start"][:2])
        check(
            d["period"] == ("上午" if hh < 12 else "下午" if hh < 18 else "晚上"),
            "具体时间与时段不符",
        )
        check(windows[0][0] >= local().isoformat()[:16], "开始时间已过")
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
    offer = sch.quote(c, d, service)
    check(offer["fee"] > 0, "报价配置有误")
    if d.get("monthly"):
        monthly = number(d["monthly"], 1, 999999) * 100
        if any(
            sum(t.startswith(m) for t in times) * offer["fee"] > monthly
            for m in {t[:7] for t in times}
        ):
            return []
    rating = d.get("minStars", 0)
    limit_km = d.get("maxKm", 0)
    check(
        type(rating) in (int, float)
        and 0 <= rating <= 5
        and type(limit_km) in (int, float)
        and 0 <= limit_km <= 100,
        "请检查距离和最低评分",
    )
    history = {
        r["worker"]: r
        for r in many(
            c,
            """SELECT worker,count(r.stars) reviews,avg(r.stars) stars,
      sum(case when o.client=? and o.state in ('已完成','已办结') and o.fee>coalesce(cl.refund,0) then 1 else 0 end) visits
      FROM orders o LEFT JOIN ratings r ON r.oid=o.id LEFT JOIN claims cl ON cl.oid=o.id WHERE o.service=? GROUP BY worker""",
            client,
            service["name"],
        )
    }
    res = []
    for w in many(
        c,
        "SELECT w.* FROM workers w JOIN accounts a ON a.id=CAST(w.id AS TEXT) WHERE w.online AND w.verified AND a.active AND w.city=?",
        city,
    ):
        if (
            service["name"] not in w["skills"].split(",")
            or w["years"] < years
            or not sch.distance(c, w, d)
            or w["km"] > min(cfg["radius"], limit_km or 100)
        ):
            continue
        if limit and offer["fee"] > limit or d.get("pet") and not w["pet"]:
            continue
        if w["kind"] != d["mode"] and not (
            w["kind"] == "长期" and w["consent"] and cfg["bridge"]
        ):
            continue
        if w["expires"] < windows[-1][1][:10]:
            continue
        if not sch.available(c, w["id"], windows):
            continue
        w.pop("cert")
        h = history.get(w["id"], {})
        w["reviews"] = h.get("reviews", 0)
        if w["reviews"]:
            w["rating"] = round(h["stars"], 2)
        elif not DEMO:
            w["rating"] = 0
        if rating > w["rating"]:
            continue
        score = personalized(w, d, h.get("visits", 0))
        res.append(w | score | offer | dict(times=times, windows=windows))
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
    w = next((w for w in matches(c, d, a["id"]) if w["id"] == d.get("worker")), None)
    if d.get("quote") is not None:
        check(w and d.get("quote") == w["windows"], "班次变化，请重新确认", 409)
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
    rates = get(c, "SELECT * FROM policy WHERE team=?", w["team"])
    for t, window in zip(w["times"], w["windows"]):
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
        c.execute(
            "INSERT INTO terms VALUES(?,?,?,?,?,?,?,?,?)",
            (
                i,
                w["team"],
                rates.get("agency", 0),
                rates.get("platform", 0),
                *window,
                w["base"],
                w["extra"],
                w["discount"],
            ),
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
    "user": {
        "待接单": ["取消"],
        "待上门": ["申请取消"],
        "已完成": ["申诉"],
        "已办结": ["复议"],
    },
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
    复议="售后中",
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
        op in ("chat", "退回", "复议", "申诉", "办结", "申请取消", "驳回取消", "完工"),
    )
    if op == "chat":
        if d.get("key"):
            key = string(d["key"])
            old = get(c, "SELECT * FROM chatkeys WHERE actor=? AND nonce=?", actor, key)
            if old:
                check(old["oid"] == i and old["body"] == body, "消息键冲突", 409)
                return {}
            c.execute("INSERT INTO chatkeys VALUES(?,?,?,?)", (actor, key, i, body))
        c.execute("DELETE FROM saved WHERE owner=? AND oid=?", (actor, i))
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
    import accounting

    if op in ("申诉", "复议"):
        accounting.open_case(c, a, o, d, body)
    if op == "办结":
        return accounting.decide(c, a, o, d, body)
    c.execute("UPDATE orders SET state=?,rev=rev+1 WHERE id=?", (AFTER[op], i))
    message(c, i, actor, "【" + op + "】" + body)
    log(c, actor, op, i)
    return {}
