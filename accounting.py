"""Integer allocation, simulated refunds, immutable cases and compensating settlements."""

from domain import *
from scheduling import interval, available


def split(net, t):
    total = t["agency"] + t["platform"]
    commission = net * total // 10000
    agency = commission * t["agency"] // total if total else 0
    return dict(worker=net - commission, agency=agency, platform=commission - agency)


def balance(c, i):
    t = get(c, "SELECT * FROM terms WHERE oid=?", i)
    gross = get(c, "SELECT coalesce(sum(cents),0) n FROM ledger WHERE oid=?", i)["n"]
    paid = get(c, "SELECT cents FROM payouts WHERE oid=?", i).get("cents", 0)
    portions = split(gross, t)
    settlements = {
        r["party"]: r for r in many(c, "SELECT * FROM settlements WHERE oid=?", i)
    }
    for p, v in list(portions.items()):
        r = settlements.get(p, {})
        portions[p + "Paid"] = r.get("cents", paid if p == "worker" else 0)
        portions[p + "Due"] = v - portions[p + "Paid"]
        portions[p + "Rev"] = r.get("rev", 0)
    return portions | dict(net=gross)


def callback(c, actor, d):
    ref = string(d.get("ref"))
    r = get(c, "SELECT * FROM returns WHERE id=?", ref)
    check(r and r["amount"] == d.get("amount"), "退款流水或金额不符", 409)
    if r["state"] == "已退款":
        return dict(ref=ref, state="已退款")
    o = get(c, "SELECT * FROM orders WHERE id=?", r["oid"])
    i = o["id"]
    check(o["state"] == "退款中", "订单状态变化", 409)
    success = number(d.get("ok"), 0, 1)
    state = "已退款" if success else "失败待重试"
    c.execute(
        "UPDATE returns SET state=?,attempts=attempts+1,at=? WHERE id=?",
        (state, now(), ref),
    )
    if success:
        check(balance(c, i)["net"] >= r["amount"], "退款超过余额", 409)
        c.execute(
            "INSERT INTO credits VALUES(?,?,?,?)",
            (ref, o["client"], r["amount"], now()),
        )
        c.execute(
            "INSERT INTO reversals VALUES(?,?,?,?)", (ref, i, -r["amount"], now())
        )
        label = (
            "冲正"
            if not get(c, "SELECT id FROM ledger WHERE oid=? AND kind='冲正'", i)
            else "冲正#" + str(r["caseid"])
        )
        c.execute(
            "INSERT INTO ledger VALUES(NULL,?,?,?,?)", (i, label, -r["amount"], now())
        )
        c.execute("UPDATE orders SET state='已办结',rev=rev+1 WHERE id=?", (i,))
        c.execute("UPDATE disputes SET closed=? WHERE id=?", (now(), r["caseid"]))
        c.execute("UPDATE claims SET refund=refund+? WHERE oid=?", (r["amount"], i))
    message(c, i, actor, f"模拟退款 {ref} · {state} ¥{r['amount'] / 100:.2f}")
    log(c, actor, state, ref)
    return dict(ref=ref, state=state)


def open_case(c, a, o, d, body):
    i = o["id"]
    check(balance(c, i)["net"] > 0, "无可申诉金额")
    check(
        not get(c, "SELECT id FROM disputes WHERE oid=? AND closed IS NULL", i),
        "已有处理中工单",
        409,
    )
    category = string(d.get("category", "服务质量"), 32)
    request = string(d.get("request", "协商处理"), 180)
    c.execute(
        "INSERT INTO disputes(oid,category,request,body,created) VALUES(?,?,?,?,?)",
        (i, category, request, body, now()),
    )
    c.execute(
        "INSERT INTO claims(oid,reason) VALUES(?,?) ON CONFLICT(oid) DO UPDATE SET reason=excluded.reason,decision=NULL",
        (i, body),
    )


def decide(c, a, o, d, body):
    i = o["id"]
    case = get(c, "SELECT * FROM disputes WHERE oid=? AND closed IS NULL", i)
    if not case:
        legacy = get(c, "SELECT * FROM claims WHERE oid=?", i)
        check(legacy, "缺少申诉记录")
        open_case(c, a, o, {}, legacy["reason"])
        case = get(c, "SELECT * FROM disputes WHERE oid=? AND closed IS NULL", i)
    net = balance(c, i)["net"]
    decision = d.get("decision", "按金额")
    check(decision in ("按金额", "驳回", "全额退款", "部分退款", "返工"))
    refund = net if decision == "全额退款" else number(d.get("refund", 0), 0, net)
    if decision == "部分退款":
        check(0 < refund < net, "请输入有效的部分退款金额")
    if decision in ("驳回", "返工"):
        check(not refund, "返工或驳回不能同时退款")
    decision = (
        decision
        if decision != "按金额"
        else "全额退款"
        if refund == net
        else "部分退款"
        if refund
        else "驳回"
    )
    c.execute(
        "UPDATE disputes SET decision=?,reason=?,amount=?,closed=? WHERE id=?",
        (decision, body, refund, None if refund else now(), case["id"]),
    )
    c.execute("UPDATE claims SET decision=? WHERE oid=?", (body, i))
    if decision == "返工":
        date_slot = slots(dict(day=d.get("day"), period=d.get("period"), mode="应急"))[
            0
        ]
        win = interval(date_slot)
        w = get(
            c,
            "SELECT w.* FROM workers w JOIN accounts a ON a.id=cast(w.id as text) WHERE w.id=? AND w.verified AND w.online AND a.active",
            o["worker"],
        )
        check(
            w
            and w["expires"] >= date_slot[:10]
            and w["team"] == o["team"]
            and available(c, w["id"], [win]),
            "原员工该时段不可返工",
            409,
        )
        child = c.execute(
            """INSERT INTO orders(client,worker,service,mode,city,area,slot,fee,state,contact,address,note,created,deadline,lat,lng)
        SELECT client,worker,service,mode,city,area,?,0,'待接单',contact,address,?,?,0,lat,lng FROM orders WHERE id=?""",
            (date_slot, "免费返工 #" + str(i), now(), i),
        ).lastrowid
        c.execute(
            "INSERT INTO terms VALUES(?,?,0,0,?,?,0,0,0)", (child, o["team"], *win)
        )
        c.execute("INSERT INTO rework VALUES(?,?,?)", (i, child, case["id"]))
        message(c, child, a["id"], "原单 #" + str(i) + " 免费返工")
        body += " · 新订单 #" + str(child)
    c.execute(
        "UPDATE orders SET state=?,rev=rev+1 WHERE id=?",
        ("退款中" if refund else "已办结", i),
    )
    message(c, i, a["id"], "【裁决】" + decision + " · " + body)
    log(c, a["id"], decision, i)
    if not refund:
        return {}
    ref = "RF" + secrets.token_hex(8)
    c.execute(
        "INSERT INTO returns VALUES(?,?,?,?,'待回执',0,?)",
        (ref, case["id"], i, refund, now()),
    )
    if d.get("channel") == "待回执":
        return dict(ref=ref, state="待回执")
    return callback(
        c, a["id"], dict(ref=ref, amount=refund, ok=int(d.get("channel") != "模拟失败"))
    )


def settle(c, a, d):
    check(a["kind"] == "admin", "需平台登记", 403)
    o = order(c, a, d.get("id"))
    i = o["id"]
    check(o["state"] in ("已完成", "已办结"), "订单冻结中", 409)
    p = d.get("party")
    check(p in ("worker", "agency", "platform"))
    b = balance(c, i)
    delta = b[p + "Due"]
    check(
        delta and delta == d.get("amount") and b[p + "Rev"] == d.get("rev"),
        "请刷新账目后重试",
        409,
    )
    c.execute(
        "INSERT INTO settlements VALUES(?,?,?,?) ON CONFLICT(oid,party) DO UPDATE SET cents=excluded.cents,rev=excluded.rev",
        (i, p, b[p], b[p + "Rev"] + 1),
    )
    log(
        c,
        a["id"],
        "线下追收" if delta < 0 else "登记结算",
        dict(order=i, party=p, delta=delta),
    )
    return {}


def enrich(c, a, o):
    i = o["id"]
    o["cases"] = many(c, "SELECT * FROM disputes WHERE oid=? ORDER BY id", i)
    o["returns"] = many(c, "SELECT * FROM returns WHERE oid=? ORDER BY caseid", i)
    o["arrangement"] = get(c, "SELECT * FROM terms WHERE oid=?", i)
    o["rework"] = many(c, "SELECT * FROM rework WHERE parent=? OR child=?", i, i)
    o["draft"] = get(
        c,
        "SELECT body FROM saved WHERE owner=? AND oid=? AND rev=?",
        a["id"],
        i,
        o["rev"],
    ).get("body", "")
    b = balance(c, i)
    if o["state"] == "已办结" and b["net"] > 0:
        o["ops"] = ["复议"] if a["kind"] == "user" else []
    if not o["fee"] and a["kind"] == "user" and o["state"] == "已完成":
        o["ops"] = []
    if a["kind"] == "user":
        for k in ["agency", "platform"]:
            o["arrangement"].pop(k, None)
    else:
        o["split"] = b
        o["paid"] = b["workerPaid"]
        o["cents"] = b["worker"]
        running = prior = 0
        for r in sorted(o["ledger"], key=lambda x: x["id"]):
            running += r["cents"]
            amount = split(running, o["arrangement"])["worker"]
            r["cents"] = amount - prior
            prior = amount
    o["frozen"] = (
        max(0, o["cents"] - o["paid"])
        if o["state"] in ("售后中", "处理中", "退款中")
        else 0
    )
