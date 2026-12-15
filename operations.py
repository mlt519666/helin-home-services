from domain import *
import base64, extensions, accounting, access


def view(c, a):
    where = {
        "user": ("o.client=?", [a["id"]]),
        "worker": ("o.worker=?", [a["id"]]),
        "lead": ("coalesce(t.team,w.team)=?", [a["team"]]),
        "admin": ("1", []),
    }
    condition, args = where[a["kind"]]
    orders = many(c, JOIN + "WHERE " + condition + " ORDER BY o.id DESC", *args)
    from collections import defaultdict

    cache = defaultdict(lambda: defaultdict(list))
    for offset in range(0, len(orders), 400):
        ids = [o["id"] for o in orders[offset : offset + 400]]
        marks = ",".join("?" for _ in ids)
        for table in [
            "ratings",
            "prefs",
            "claims",
            "terms",
            "collections_log",
            "support",
            "ledger",
            "settlements",
            "returns",
            "disputes",
            "payouts",
            "media",
            "receipts",
            "saved",
            "messages",
            "rework",
            "reallocations",
        ]:
            cols = {
                "media": "id,mime,owner,rev,at,oid",
                "messages": "m.*,coalesce(u.name,'系统') sender,exists(select 1 from chat_images where mid=m.id) picture",
            }.get(table, "*")
            source = (
                "messages m LEFT JOIN accounts u ON m.author=u.id"
                if table == "messages"
                else table
            )
            key = "parent" if table in ("rework", "reallocations") else "oid"
            cond = f"{key} IN ({marks})"
            params = ids
            if table == "rework":
                cond += f" OR child IN ({marks})"
                params = ids + ids
            if table == "receipts":
                cond += " AND actor=?"
                params = ids + [a["id"]]
            if table == "saved":
                cond += " AND owner=?"
                params = ids + [a["id"]]
            suffix = {
                "messages": " ORDER BY m.id",
                "returns": " ORDER BY caseid",
                "media": " ORDER BY id",
                "disputes": " ORDER BY id",
                "ledger": " ORDER BY id",
            }.get(table, "")
            for r in many(
                c, f"SELECT {cols} FROM {source} WHERE {cond}" + suffix, *params
            ):
                cache[r[key]][table].append(r)
                if table == "rework" and r["child"] in ids:
                    cache[r["child"]][table].append(r)
    for o in orders:
        i = o["id"]
        if a["kind"] == "lead" or (
            a["kind"] == "worker"
            and o["state"] not in ("待上门", "已到达", "服务中", "取消申请")
        ):
            for private in ("address", "contact", "lat", "lng"):
                o.pop(private, None)
        bag = cache[i]

        def single(k):
            return bag[k][0] if bag[k] else {}

        o["msgs"] = bag["messages"]
        last = single("receipts").get("last", 0)
        o["unread"] = sum(m["id"] > last and m["author"] != a["id"] for m in o["msgs"])
        o["prefs"] = single("prefs")
        o["retry"] = (
            o["mode"] == "应急"
            and o["state"] in ("已拒单", "已超时")
            and not bag["reallocations"]
        )
        o["attempt"] = len(chain(c, i)) if o["retry"] else 0
        o["support"] = single("support")
        if a["kind"] in ("admin", "user"):
            o["collection"] = single("collections_log")
            if a["kind"] == "user" and o["collection"]:
                o["collection"] = dict(ref=True, amount=o["collection"]["amount"])
        o["paid"] = single("payouts").get("cents", 0)
        o["ops"] = OPS[a["kind"]].get(o["state"], [])
        o["media"] = bag["media"]
        o["ledger"] = bag["ledger"]
        o["cents"] = sum(r["cents"] for r in o["ledger"])
        o["claim"] = single("claims")
        o["rating"] = single("ratings")
        o["cases"] = bag["disputes"]
        o["returns"] = bag["returns"]
        o["arrangement"] = single("terms")
        o["rework"] = bag["rework"]
        draft = single("saved")
        o["draft"] = draft["body"] if draft.get("rev") == o["rev"] else ""
        b = accounting.amounts(
            o["arrangement"], o["cents"], o["paid"], bag["settlements"]
        )
        accounting.enrich(a, o, b)
    import market

    services = many(c, "SELECT * FROM services")
    admin = a["kind"] == "admin"
    return dict(
        me=a,
        orders=orders,
        staff=staff(c, a),
        services=services,
        regions=market.REGIONS if DEMO else {},
        groups={g[0]: g[1:] for g in market.GROUPS} if DEMO else {},
        fees={r["name"]: r["fee"] for r in services if r["live"]},
        cities=many(c, "SELECT * FROM cities"),
        today=day().isoformat(),
        tomorrow=(day() + timedelta(days=1)).isoformat(),
        period=next(
            (p for p, end in zip(PERIODS, [12, 18, 22]) if local().hour < end), ""
        ),
        cfg=get(c, "SELECT * FROM settings"),
        accounts=many(c, "SELECT id,name,kind,team,active FROM accounts")
        if admin
        else [],
        audit=many(c, "SELECT * FROM audit ORDER BY id DESC LIMIT 200")
        if admin
        else [],
    )


def manage(c, a, op, d):
    k = a["kind"]
    actor = a["id"]
    admin = k == "admin"

    def flag():
        return number(d.get("on"), 0, 1)

    def target():
        i = number(d.get("worker"), 1, 999999)
        w = next((r for r in staff(c, a) if r["id"] == i), None)
        check(w, "无员工管理权限", 403)
        return w

    before = {}
    if op == "settings":
        before = get(c, "SELECT * FROM settings")
    if op == "city":
        before = get(c, "SELECT * FROM cities WHERE name=?", d.get("name"))
    if op == "price":
        before = get(c, "SELECT * FROM services WHERE name=?", d.get("name"))
    if op == "invite":
        check(k in ("lead", "admin"), "无权限", 403)
        name = string(d.get("name"), 20)
        team = a["team"] if k == "lead" else string(d.get("team"), 24)
        check(d.get("kind") in ("应急", "长期"))
        skills = string(d.get("skills"))
        check(
            set(skills.split(","))
            <= {x[0] for x in c.execute("SELECT name FROM services")},
            "技能名称无效，用英文逗号分隔",
        )
        i = c.execute(
            "INSERT INTO workers(name,team,kind,skills,years,rating,km,online,verified,city,review,cert) VALUES(?,?,?,?,?,4.5,3,1,0,?,'待提交','')",
            (
                name,
                team,
                d["kind"],
                skills,
                number(d.get("years"), 0, 65),
                string(d.get("city")),
            ),
        ).lastrowid
        code = secrets.token_urlsafe(24)
        c.execute(
            "INSERT INTO accounts(id,name,kind,team,secret) VALUES(?,?,'worker',?,?)",
            (str(i), name, team, sha(code)),
        )
        log(c, actor, op, i)
        access.invite(c, str(i), code)
        return dict(code=code, id=i)
    if op == "enroll":
        check(admin, "无权限", 403)
        kind = d.get("kind")
        check(kind in ("user", "lead"))
        ident = secrets.token_hex(6)
        code = secrets.token_urlsafe(24)
        c.execute(
            "INSERT INTO accounts(id,name,kind,team,secret) VALUES(?,?,?,?,?)",
            (
                ident,
                string(d.get("name"), 30),
                kind,
                string(d.get("team", ""), 24, kind == "lead"),
                sha(code),
            ),
        )
        log(c, actor, op, ident)
        access.invite(c, ident, code)
        return dict(code=code, id=ident)
    if op in ("switch", "consent", "pet"):
        check(k == "worker", "无权限", 403)
        field = {"switch": "online", "consent": "consent", "pet": "pet"}[op]
        c.execute("UPDATE workers SET " + field + "=? WHERE id=?", (flag(), actor))
    elif op == "rest":
        w = target()
        slot = slots(d | dict(count=1, mode="应急"))[0]
        if flag():
            lo, hi = {
                "上午": ("00:00", "12:00"),
                "下午": ("12:00", "18:00"),
                "晚上": ("18:00", "24:00"),
            }[slot[10:]]
            check(
                not any(
                    r["starts"] < slot[:10] + "T" + hi
                    and r["ends"] > slot[:10] + "T" + lo
                    for r in extensions.sch.active(c, w["id"])
                ),
                "存在跨时段订单",
            )
        check(
            not get(
                c,
                f"SELECT id FROM orders WHERE worker=? AND slot=? AND state IN {BUSY}",
                w["id"],
                slot,
            ),
            "已有订单，不能休息",
        )
        c.execute(
            "INSERT OR IGNORE INTO rest VALUES(?,?)"
            if flag()
            else "DELETE FROM rest WHERE worker=? AND slot=?",
            (w["id"], slot),
        )
    elif op == "cert":
        check(k == "worker", "无权限", 403)
        if not DEMO:
            check(d.get("base64"), "请上传凭证图片供机构与平台核验")
        until = date.fromisoformat(string(d.get("expires"), 10))
        check(until >= day(), "证件已过期")
        c.execute(
            "UPDATE workers SET cert=?,expires=?,verified=0,review='待审核',rev=rev+1 WHERE id=?",
            (string(d.get("cert"), 200), until.isoformat(), actor),
        )
        if d.get("base64"):
            raw = base64.b64decode(d["base64"], validate=True)
            mime = (
                "image/png"
                if raw.startswith(bytes.fromhex("89504e470d0a1a0a"))
                else "image/jpeg"
                if raw.startswith(bytes.fromhex("ffd8ff"))
                else ""
            )
            import attachments

            check(
                mime and len(raw) <= 5 * 1024**2 and attachments.inspect(raw) == mime,
                "资质仅支持5MB内PNG/JPG",
            )
            c.execute(
                "INSERT INTO certificates SELECT id,rev,?,?,NULL FROM workers WHERE id=?",
                (raw, mime, actor),
            )
    elif op == "verify":
        check(admin, "无权限", 403)
        w = target()
        check(w["rev"] == d.get("rev") and w["review"] == "待审核", "资质已变化", 409)
        check(
            not flag()
            or not get(
                c,
                "SELECT rev FROM certificates WHERE worker=? AND rev=? AND checkby IS NULL",
                w["id"],
                w["rev"],
            ),
            "机构尚未初审",
        )
        check(not flag() or w["expires"] >= day().isoformat(), "资质过期")
        c.execute(
            "UPDATE workers SET verified=?,review=?,rev=rev+1 WHERE id=?",
            (
                flag(),
                "已通过" if flag() else "退回：" + string(d.get("reason")),
                w["id"],
            ),
        )
    elif op == "active":
        ident = string(d.get("account"), 40)
        check(admin or k == "lead" and str(target()["id"]) == ident, "无权限", 403)
        check(ident != "admin" and get(c, "SELECT id FROM accounts WHERE id=?", ident))
        if not flag():
            check(
                not get(
                    c,
                    f"SELECT id FROM orders WHERE (CAST(worker AS TEXT)=? OR client=?) AND (state IN {BUSY} OR state IN ('售后中','处理中','退款中'))",
                    ident,
                    ident,
                ),
                "请先处理在途订单",
            )
            c.execute("DELETE FROM sessions WHERE account=?", (ident,))
        c.execute("UPDATE accounts SET active=? WHERE id=?", (flag(), ident))
    elif op == "reset":
        check(admin, "无权限", 403)
        ident = string(d.get("account"))
        check(ident != "admin" and get(c, "SELECT id FROM accounts WHERE id=?", ident))
        code = secrets.token_urlsafe(24)
        c.execute("UPDATE accounts SET secret=?,wx=NULL WHERE id=?", (sha(code), ident))
        c.execute("DELETE FROM sessions WHERE account=?", (ident,))
        c.execute("DELETE FROM credentials WHERE actor=?", (ident,))
        log(c, actor, op, ident)
        access.invite(c, ident, code)
        return dict(code=code, id=ident)
    elif op == "city":
        check(admin, "无权限", 403)
        c.execute(
            "INSERT INTO cities VALUES(?,?) ON CONFLICT(name) DO UPDATE SET live=excluded.live",
            (string(d.get("name"), 20), flag()),
        )
    elif op == "price":
        check(admin, "无权限", 403)
        check(
            c.execute(
                "UPDATE services SET fee=?,live=? WHERE name=?",
                (number(d.get("fee"), 1, 9999999), flag(), string(d.get("name"))),
            ).rowcount
        )
    elif op == "settings":
        check(admin, "无权限", 403)
        c.execute(
            "UPDATE settings SET bridge=?,timeout=?,radius=?",
            (
                flag(),
                number(d.get("timeout"), 30, 3600),
                number(d.get("radius"), 1, 100),
            ),
        )
    else:
        raise Reject("未知操作")
    if before:
        log(c, actor, op + "·变更前", before)
    log(
        c,
        actor,
        op,
        {
            key: d[key]
            for key in (
                "name",
                "account",
                "worker",
                "on",
                "fee",
                "day",
                "period",
                "timeout",
                "radius",
                "rev",
            )
            if key in d
        },
    )
    return {}


def media(c, a, op, d):
    if op == "file":
        x = get(
            c, "SELECT oid,mime FROM media WHERE id=?", number(d.get("id"), 1, 10**10)
        )
        check(x, "附件不存在", 404)
        order(c, a, x["oid"])
        return get(c, "SELECT content FROM media WHERE id=?", d["id"])["content"], x[
            "mime"
        ]
    o = order(c, a, d.get("id"))
    check(
        a["kind"] == "worker"
        and o["state"] == "服务中"
        or a["kind"] == "user"
        and o["state"] in ("已完成", "售后中", "处理中", "已办结"),
        "当前不可上传",
        403,
    )
    check(o["rev"] == d.get("rev"), "状态已变化", 409)
    if op == "deleteFile":
        check(
            c.execute(
                "DELETE FROM media WHERE id=? AND oid=? AND owner=? AND rev=?",
                (number(d.get("file"), 1, 10**10), o["id"], a["id"], o["rev"]),
            ).rowcount
        )
        return {}
    import attachments

    if op == "chunk":
        raw = attachments.part(c, a, o, d)
        if isinstance(raw, dict):
            return raw
    else:
        raw = base64.b64decode(d.get("base64", ""), validate=True)
    mime = attachments.inspect(raw)
    check(
        mime and 0 < len(raw) <= (50 if mime == "video/mp4" else 10) * 1024**2,
        "仅支持 PNG、JPG（10 MB）、MP4（50 MB）",
    )
    check(
        get(c, "SELECT count(*) n FROM media WHERE oid=? AND rev=?", o["id"], o["rev"])[
            "n"
        ]
        < 6,
        "每次最多六份材料",
    )
    i = c.execute(
        "INSERT INTO media VALUES(NULL,?,?,?,?,?,?)",
        (o["id"], a["id"], mime, raw, o["rev"], now()),
    ).lastrowid
    if op == "chunk":
        attachments.finish(c, a, o, d, i)
    return dict(id=i, complete=True)


def run(c, a, op, d):
    import dispatch_pool as pool

    if op in ("paymentIntent", "refundIntent"):
        import payment_port

        return payment_port.prepare(c, a, op, d)

    if op in ("fanout", "broadcast", "claim", "decline", "withdraw"):
        return pool.act(c, a, op, d)
    if op in ("chatImage", "chatFile"):
        return pool.picture(c, a, op, d)
    if op == "collect":
        check(a["kind"] == "admin", "仅平台可确认收款", 403)
        o = order(c, a, d.get("id"))
        check(
            o["state"] == "已完成" and o["fee"] > 0 and o["fee"] == d.get("amount"),
            "请核对订单状态和实收金额",
            409,
        )
        ref = string(d.get("ref"), 64)
        existing = get(
            c, "select * from collections_log where oid=? or ref=?", o["id"], ref
        )
        if existing:
            check(
                existing["oid"] == o["id"] and existing["ref"] == ref,
                "流水号或订单已登记",
                409,
            )
            return {}
        c.execute(
            "insert into collections_log values(?,?,?,?,?)",
            (o["id"], ref, o["fee"], a["id"], now()),
        )
        message(c, o["id"], a["id"], "已登记线下收款 ¥%.2f" % (o["fee"] / 100))
        log(c, a["id"], op, o["id"])
        return {}
    if op == "since":
        o = order(c, a, d.get("id"))
        last = number(d.get("after", 0), 0, 10**12)
        rows = many(
            c,
            "SELECT m.id,m.author,coalesce(a.name,'系统') sender,exists(select 1 from chat_images where mid=m.id) picture,m.body,m.at FROM messages m LEFT JOIN accounts a ON a.id=m.author WHERE m.oid=? AND m.id>? ORDER BY m.id LIMIT 100",
            o["id"],
            last,
        )
        return dict(messages=rows, rev=o["rev"])
    if op in ("view", "version"):
        version = (
            str(get(c, "SELECT rev FROM snapshot_key WHERE id=1")["rev"])
            + "-"
            + str(now() // 60)
        )
        if op == "version":
            return dict(version=version)
        return extensions.enrich_view(c, a, view(c, a)) | dict(
            version=version, calls=pool.listing(c, a), fanout=pool.fanout(c)
        )
    if op in ("support", "resolve", "payout"):
        o = order(c, a, d.get("id"))
        i = o["id"]
        if op == "support":
            check(
                a["kind"] == "user"
                and o["state"] in ("已超时", "已拒单")
                and o["mode"] == "应急"
            )
            c.execute("INSERT INTO support(oid,at) VALUES(?,?)", (i, now()))
            note = "已申请人工协调"
        else:
            check(a["kind"] == "admin", "无权限", 403)
            if op == "resolve":
                check(
                    c.execute(
                        "UPDATE support SET done=1 WHERE oid=? AND done=0", (i,)
                    ).rowcount
                )
                note = "人工协调结果：" + string(d.get("body"), 300)
            else:
                check(o["state"] in ("已完成", "已办结"), "当前不可结算")
                b = accounting.balance(c, i)
                check(not b["workerRev"], "已登记结算", 409)
                cents = b["worker"]
                check(cents == d.get("cents") and cents > 0, "结算额变化")
                check(
                    not get(c, "SELECT oid FROM payouts WHERE oid=?", i),
                    "已登记结算",
                    409,
                )
                c.execute(
                    "INSERT INTO payouts VALUES(?,?,?,?)", (i, cents, a["id"], now())
                )
                note = "登记线下结算（分）" + str(cents)
        message(c, i, a["id"], note)
        log(c, a["id"], op, i)
        return {}
    if op in (
        "plan",
        "wages",
        "attendance",
        "preview",
        "settle",
        "policy",
        "callback",
        "zone",
        "catalog",
        "parse",
        "draft",
        "proof",
        "precheck",
        "transfer",
    ):
        return extensions.extra(c, a, op, d)
    if op == "rate":
        o = order(c, a, d.get("id"))
        check(
            a["kind"] == "user" and o["state"] in ("已完成", "已办结") and o["fee"] > 0,
            "仅限本人的已完成订单",
            403,
        )
        check(not get(c, "SELECT oid FROM ratings WHERE oid=?", o["id"]), "已评价", 409)
        c.execute(
            "INSERT INTO ratings VALUES(?,?,?,?)",
            (
                o["id"],
                number(d.get("stars"), 1, 5),
                string(d.get("comment", ""), 200, False),
                now(),
            ),
        )
        log(c, a["id"], "服务评价", o["id"])
        return {}
    if op == "alternatives":
        choices = []
        first = date.fromisoformat(string(d.get("day"), 10))
        for step in range(4):
            for p in PERIODS:
                dt = (first + timedelta(days=step)).isoformat()
                if p == d.get("period") and not step:
                    continue
                try:
                    count = len(
                        matches(c, d | dict(day=dt, period=p, start=""), a["id"])
                    )
                except Reject:
                    continue
                if count:
                    choices.append(dict(day=dt, period=p, count=count))
                if len(choices) >= 3:
                    return choices
        return choices
    if op == "match":
        return matches(c, d, a["id"])
    if op == "book":
        return book(c, a, d)
    if op in ("file", "upload", "chunk", "deleteFile"):
        return media(c, a, op, d)
    if op in AFTER or op in ("chat", "read"):
        return change(c, a, op, d)
    return manage(c, a, op, d)
