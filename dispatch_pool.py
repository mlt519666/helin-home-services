"""Limited emergency fanout. The order and acceptance commit together."""

from domain import *
import base64, attachments


def fanout(c):
    return get(c, "SELECT width FROM dispatch_config WHERE id=1")["width"]


def open_call(c, a, d):
    check(
        a["kind"] == "user" and d.get("mode") == "应急" and not d.get("parent"),
        "仅顾客可发起新应急单",
        403,
    )
    key = string(d.get("key"), 96)
    check(len(key) >= 8)
    digest = sha(json.dumps(d, sort_keys=True))
    prev = get(c, "SELECT * FROM calls WHERE client=? AND nonce=?", a["id"], key)
    if prev:
        check(prev["digest"] == digest, "请求内容已改变", 409)
        return dict(id=prev["id"])
    for field, limit in [
        ("area", 40),
        ("contact", 60),
        ("address", 150),
        ("note", 300),
    ]:
        string(d.get(field, ""), limit, field != "note")
    check(
        type(d.get("minutes", 120)) == int and isinstance(d.get("start", ""), str),
        "时间不正确",
    )
    rows = sorted(matches(c, d, a["id"]), key=lambda w: (w["km"], -w["score"]))
    check(rows and rows[0]["fee"] == d.get("fee"), "暂无可约人员或价格已变", 409)
    check(
        not get(
            c,
            "select id from calls where client=? and state='呼叫中' and deadline>?",
            a["id"],
            now(),
        ),
        "请先处理进行中的呼叫",
        409,
    )
    check(
        all(d.get(k) is None for k in ("lat", "lng"))
        or all(
            type(d.get(k)) in (int, float) and abs(d[k]) <= limit
            for k, limit in [("lat", 90), ("lng", 180)]
        ),
        "请检查定位",
    )
    end = now() + get(c, "SELECT timeout FROM settings")["timeout"]
    data = {
        k: d[k]
        for k in (
            "service",
            "city",
            "area",
            "mode",
            "day",
            "period",
            "minutes",
            "start",
            "years",
            "budget",
            "pet",
            "maxKm",
            "minStars",
            "lat",
            "lng",
            "fee",
            "address",
            "contact",
            "note",
        )
        if k in d
    }
    i = c.execute(
        "INSERT INTO calls(client,nonce,digest,payload,deadline,state,width) VALUES(?,?,?,?,?,'呼叫中',?)",
        (a["id"], key, digest, json.dumps(data), end, fanout(c)),
    ).lastrowid
    c.executemany(
        "INSERT INTO candidates VALUES(?,?,?,0)",
        [(i, w["id"], j) for j, w in enumerate(rows[:12])],
    )
    log(c, a["id"], "附近呼叫", i)
    return dict(id=i)


def invited(c, r):
    return [
        str(x[0])
        for x in c.execute(
            "select worker from candidates where cid=? and declined=0 order by seq limit ?",
            (r["id"], r["width"]),
        )
    ]


def listing(c, a):
    k = a["kind"]
    if k == "lead":
        return []
    cond, args = {
        "admin": ("1", ()),
        "user": ("client=?", (a["id"],)),
        "worker": (
            "state='呼叫中' AND deadline>? AND id IN (SELECT cid FROM candidates WHERE worker=? AND declined=0)",
            (now(), a["id"]),
        ),
    }[k]
    out = []
    for r in many(
        c, "select * from calls where " + cond + " order by id desc limit 100", *args
    ):
        ids = invited(c, r)
        if k == "worker" and a["id"] not in ids:
            continue
        d = json.loads(r["payload"])
        status = r["state"]
        if status == "呼叫中" and now() >= r["deadline"]:
            status = "已超时"
        out.append(
            dict(
                id=r["id"],
                state=status,
                deadline=r["deadline"],
                oid=r["oid"],
                count=len(ids),
                **{
                    f: d[f] for f in ("service", "city", "area", "day", "period", "fee")
                },
                start=d.get("start", ""),
                minutes=d.get("minutes", 120),
            )
        )
    return out


def act(c, a, op, d):
    if op == "fanout":
        check(a["kind"] == "admin", "无权限", 403)
        c.execute(
            "UPDATE dispatch_config SET width=? WHERE id=1",
            (number(d.get("width"), 1, 6),),
        )
        log(c, a["id"], op, d["width"])
        return {}
    if op == "broadcast":
        return open_call(c, a, d)
    i = number(d.get("id"), 1, 10**10)
    r = get(c, "SELECT * FROM calls WHERE id=?", i)
    check(r, "呼叫不存在", 404)
    if op == "withdraw":
        check(r["client"] == a["id"], "无权限", 403)
    else:
        check(a["kind"] == "worker" and a["id"] in invited(c, r), "无接单权限", 403)
    check(r["state"] == "呼叫中" and now() < r["deadline"], "已结束或已被抢单", 409)
    state = "已撤回"
    oid = None
    if op == "decline":
        c.execute(
            "update candidates set declined=1 where cid=? and worker=?", (i, a["id"])
        )
        state = "呼叫中" if invited(c, r) else "无人接单"
    if op == "claim":
        owner = get(
            c, "select id,kind from accounts where id=? and active", r["client"]
        )
        check(owner, "客户已停用", 409)
        data = json.loads(r["payload"])
        oid = book(
            c,
            owner,
            data | dict(worker=int(a["id"]), key="pool-" + secrets.token_hex(16)),
        )["id"]
        change(c, a, "接单", dict(id=oid, rev=1))
        state = "已接单"
    c.execute("UPDATE calls SET state=?,oid=? WHERE id=?", (state, oid, i))
    log(c, a["id"], op, i)
    return dict(id=i, oid=oid)


def picture(c, a, op, d):
    if op == "chatImage":
        o = order(c, a, d.get("id"))
        raw = base64.b64decode(string(d.get("base64"), 7100000), validate=True)
        mime = attachments.inspect(raw)
        check(
            mime in ("image/jpeg", "image/png") and len(raw) <= 5242880,
            "请选择 5 MB 内的 PNG 或 JPG",
        )
        mid = c.execute(
            "INSERT INTO messages VALUES(NULL,?,?,?,?)",
            (o["id"], a["id"], "【图片】", now()),
        ).lastrowid
        c.execute("INSERT INTO chat_images VALUES(?,?,?)", (mid, mime, raw))
        return dict(id=mid)
    m = get(c, "SELECT oid FROM messages WHERE id=?", number(d.get("id"), 1, 10**10))
    check(m, "消息不存在", 404)
    order(c, a, m["oid"])
    row = get(c, "SELECT * FROM chat_images WHERE mid=?", d["id"])
    check(row, "无图片", 404)
    return row["content"], row["mime"]
