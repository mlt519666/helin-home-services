"""Local calendar, contract snapshots and payroll calculations in integer cents."""

from domain import *
from datetime import time as clock
import calendar, math

START = {"上午": "09:00", "下午": "14:00", "晚上": "19:00"}


def interval(slot, start="", minutes=120):
    t = clock.fromisoformat(string(start or START[slot[10:]], 5))
    check(
        t.tzinfo is None
        and t.isoformat(timespec="minutes") == (start or START[slot[10:]]),
        "时间应为 HH:mm",
    )
    a = datetime.combine(date.fromisoformat(slot[:10]), t)
    b = a + timedelta(minutes=number(minutes, 15, 720))
    return [x.isoformat(timespec="minutes") for x in (a, b)]


def migrate(c):
    for o in many(
        c,
        "SELECT o.*,w.team FROM orders o JOIN workers w ON w.id=o.worker LEFT JOIN terms t ON t.oid=o.id WHERE t.oid IS NULL",
    ):
        c.execute(
            "INSERT INTO terms VALUES(?,?,0,0,?,?,?,0,0)",
            (o["id"], o["team"], *interval(o["slot"]), o["fee"]),
        )


def shifts(c, i):
    return many(c, "SELECT * FROM shifts WHERE worker=? ORDER BY start", i)


def minutes(r):
    return int(
        (
            datetime.fromisoformat(r["finish"]) - datetime.fromisoformat(r["start"])
        ).total_seconds()
        // 60
    )


def active(c, i):
    return many(
        c,
        f"SELECT t.starts,t.ends FROM terms t JOIN orders o ON o.id=t.oid WHERE o.worker=? AND o.state IN {BUSY}",
        i,
    )


def available(c, i, windows):
    reserved = active(c, i)
    plan = get(c, "SELECT * FROM plans WHERE worker=?", i)
    off = [x[0] for x in c.execute("SELECT slot FROM rest WHERE worker=?", (i,))]
    for start, end in windows:
        if any(start < r["ends"] and end > r["starts"] for r in reserved):
            return False
        for x in off:
            lo, hi = {
                "上午": ("00:00", "12:00"),
                "下午": ("12:00", "18:00"),
                "晚上": ("18:00", "24:00"),
            }[x[10:]]
            if start < x[:10] + "T" + hi and end > x[:10] + "T" + lo:
                return False
        if plan and not get(
            c,
            "SELECT id FROM shifts WHERE worker=? AND start<=? AND finish>=? AND status IN ('排班','出勤')",
            i,
            start,
            end,
        ):
            return False
    return True


def quote(c, d, s):
    cat = get(c, "SELECT * FROM catalog WHERE service=?", s["name"])
    extra = cat.get("urgent", 0) if d["mode"] == "应急" else 0
    return dict(
        base=s["fee"],
        extra=extra,
        discount=cat.get("discount", 0),
        details=cat.get("details", "按次上门服务"),
        excluded=cat.get("excluded", "特殊材料与额外工时另行确认"),
        fee=s["fee"] + extra - cat.get("discount", 0),
    )


def distance(c, w, d):
    t = get(c, "SELECT * FROM territories WHERE worker=?", w["id"])
    if t.get("areas") and d.get("area") not in t["areas"].split(","):
        return False
    w["distanceSource"] = "档案距离"
    if (
        t.get("lat") is not None
        and d.get("lat") is not None
        and d.get("lng") is not None
    ):
        lat, lon = d["lat"], d["lng"]
        check(
            type(lat) in (float, int)
            and type(lon) in (float, int)
            and abs(lat) <= 90
            and abs(lon) <= 180
        )
        a, b = math.radians(lat), math.radians(t["lat"])
        h = (
            math.sin((b - a) / 2) ** 2
            + math.cos(a)
            * math.cos(b)
            * math.sin(math.radians(t["lng"] - lon) / 2) ** 2
        )
        w["km"] = round(12742 * math.asin(min(1, math.sqrt(h))), 2)
        w["distanceSource"] = "坐标直线距离"
    return True


def scope(c, a, d, write=True):
    i = number(d.get("worker"), 1, 999999)
    w = get(c, "SELECT * FROM workers WHERE id=?", i)
    check(
        w
        and (
            a["kind"] == "admin"
            or a["kind"] == "lead"
            and w["team"] == a["team"]
            or not write
            and a["id"] == str(i)
        ),
        "没有该员工权限",
        403,
    )
    return w


def plan(c, a, d):
    w = scope(c, a, d)
    i = w["id"]
    check(w["kind"] == "长期", "请选择长期员工")
    old = get(c, "SELECT * FROM plans WHERE worker=?", i)
    check(old.get("rev", 0) == d.get("rev", 0), "合同版本变化", 409)
    first, last = [date.fromisoformat(string(d.get(k), 10)) for k in ("first", "last")]
    renew = bool(old and first.isoformat()[:7] > old["last"][:7])
    if renew:
        closed = {
            x["month"]
            for x in many(
                c, "SELECT month FROM payroll WHERE worker=? AND state='已发放'", i
            )
        }
        months = {x["start"][:7] for x in shifts(c, i)}
        check(months <= closed, "续签前请完成旧合同各月份工资发放")
        c.execute(
            "INSERT INTO archived_plans VALUES(?,?,?,?,?)",
            (i, old["rev"], old["first"], old["last"], json.dumps(old)),
        )
    else:
        check(
            not get(
                c, "SELECT worker FROM payroll WHERE worker=? AND state!='草稿'", i
            ),
            "已封账，不能重写合同",
        )
    check(0 <= (last - first).days < 730, "合同范围为 1 至 730 天")
    week = string(d.get("week"), 7)
    check(set(week) <= set("1234567"), "工作日用 1 至 7 表示")
    start, finish = [string(d.get(k), 5) for k in ("starts", "ends")]
    for t in (start, finish):
        check(clock.fromisoformat(t).isoformat(timespec="minutes") == t, "请用 HH:mm")
    check(start != finish, "起止不能相同")
    salary = number(d.get("salary"), 1, 100000000)
    trial = number(d.get("trial", 0), 0, 365)
    rate = number(d.get("trialRate", 100), 0, 100)
    overtime = number(d.get("overtime", 0), 0, 1000000)
    new = []
    for n in range((last - first).days + 1):
        dt = first + timedelta(days=n)
        if str(dt.isoweekday()) in week:
            x = dt.isoformat() + "T" + start
            y = (dt + timedelta(days=int(finish < start))).isoformat() + "T" + finish
            new.append((i, x, y))
    check(new, "工作日未落在合同内")
    for r in active(c, i):
        check(
            any(x <= r["starts"] and y >= r["ends"] for _, x, y in new),
            "排班与在途订单冲突",
        )
    if renew:
        check(
            not get(
                c, "SELECT id FROM shifts WHERE worker=? AND finish>?", i, new[0][1]
            ),
            "新班与旧合同跨日班重叠",
        )
    else:
        check(
            not get(c, "SELECT id FROM shifts WHERE worker=? AND status!='排班'", i),
            "请先处理已确认的考勤记录",
        )
        c.execute("DELETE FROM shifts WHERE worker=?", (i,))
        c.execute("DELETE FROM payroll WHERE worker=?", (i,))
    c.execute(
        "INSERT OR REPLACE INTO plans VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            i,
            w["team"],
            first.isoformat(),
            last.isoformat(),
            week,
            start,
            finish,
            salary,
            trial,
            rate,
            overtime,
            old.get("rev", 0) + 1,
        ),
    )
    c.executemany(
        "INSERT INTO shifts(worker,start,finish,status) VALUES(?,?,?,'排班')", new
    )
    return dict(count=len(new))


def payroll(c, i, month):
    first = date.fromisoformat(month + "-01")
    p = get(c, "SELECT * FROM plans WHERE worker=?", i)
    check(p, "尚未建合同")
    closed = get(
        c,
        "SELECT detail FROM payroll WHERE worker=? AND month=? AND state='已发放'",
        i,
        month,
    )
    if closed:
        return json.loads(closed["detail"])
    rows = many(
        c,
        "SELECT * FROM shifts WHERE worker=? AND substr(start,1,7)=? ORDER BY start",
        i,
        month,
    )
    check(rows, "本月没有排班")
    days = sum(
        str(date(first.year, first.month, x).isoweekday()) in p["week"]
        for x in range(1, calendar.monthrange(first.year, first.month)[1] + 1)
    )
    standard = days * minutes(rows[0])
    weighted = actual = extra = 0
    trial = date.fromisoformat(p["first"]) + timedelta(days=p["trial"])
    for r in rows:
        if r["status"] == "出勤":
            actual += r["actual"]
            extra += r["extra"]
            weighted += r["actual"] * (
                p["trialRate"] if date.fromisoformat(r["start"][:10]) < trial else 100
            )
    base = (p["salary"] * weighted + standard * 50) // (standard * 100)
    allowance = (p["overtime"] * extra + 30) // 60
    return dict(
        standard=standard,
        planned=sum(minutes(r) for r in rows),
        actual=actual,
        extra=extra,
        base=base,
        allowance=allowance,
        pending=sum(r["status"] == "排班" for r in rows),
        total=base + allowance,
    )


def attendance(c, a, d):
    r = get(c, "SELECT * FROM shifts WHERE id=?", number(d.get("id"), 1, 10**12))
    check(r, "班次已变化", 409)
    i = r["worker"]
    scope(c, a, dict(worker=i))
    check(r["rev"] == d.get("rev"), "考勤版本已变化", 409)
    check(
        not get(
            c,
            "SELECT worker FROM payroll WHERE worker=? AND month=? AND state!='草稿'",
            i,
            r["start"][:7],
        ),
        "工资已封账",
    )
    status = d.get("status")
    check(status in ["排班", "出勤", "请假", "缺勤"])
    if status in ["请假", "缺勤"]:
        check(
            not any(
                r["start"] < x["ends"] and r["finish"] > x["starts"]
                for x in active(c, i)
            ),
            "存在在途订单",
        )
    if status == "出勤" and not DEMO:
        check(r["finish"] <= local().isoformat()[:16], "尚未下班")
    actual = (
        number(d.get("actual", minutes(r)), 0, minutes(r)) if status == "出勤" else 0
    )
    extra = number(d.get("extra", 0), 0, 720) if status == "出勤" else 0
    c.execute(
        "UPDATE shifts SET status=?,actual=?,extra=?,note=?,rev=rev+1 WHERE id=?",
        (status, actual, extra, string(d.get("note", ""), 100, False), r["id"]),
    )
    c.execute(
        "DELETE FROM payroll WHERE worker=? AND month=? AND state='草稿'",
        (i, r["start"][:7]),
    )
    return {}


def wages(c, a, d):
    w = scope(c, a, d)
    i = w["id"]
    m = string(d.get("month"), 7)
    row = get(c, "SELECT * FROM payroll WHERE worker=? AND month=?", i, m)
    check(row.get("rev", 0) == d.get("rev", 0), "工资版本变化", 409)
    target = d.get("state")
    allowed = {
        "": ["草稿"],
        "草稿": ["已确认"],
        "已确认": ["已发放", "草稿"],
        "已发放": [],
    }
    check(target in allowed[row.get("state", "")], "不能重复执行该操作", 409)
    if row:
        check(a["kind"] == "admin", "需平台复核", 403)
    result = payroll(c, i, m)
    if target != "草稿":
        check(result["pending"] == 0, "还有未确认考勤")
        check(result["total"] == row["total"], "金额变化", 409)
    c.execute(
        "INSERT OR REPLACE INTO payroll VALUES(?,?,?,?,?,?,?)",
        (
            i,
            m,
            w["team"],
            json.dumps(result),
            result["total"],
            target,
            row.get("rev", 0) + 1,
        ),
    )
    return result
