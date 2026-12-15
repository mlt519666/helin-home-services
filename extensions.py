from domain import *
import scheduling as sch, accounting as acc
from intelligence import understand
import base64


def enrich_view(c, a, v):
    v["catalog"] = many(c, "SELECT * FROM catalog")
    v["policy"] = [
        x
        for x in many(c, "SELECT * FROM policy")
        if a["kind"] == "admin" or a["kind"] == "lead" and a["team"] == x["team"]
    ]
    v["credits"] = many(c, "SELECT * FROM credits WHERE client=?", a["id"])
    index = {w["id"]: w for w in v["staff"]}
    ids = list(index)
    for w in index.values():
        w.update(zone={}, contract={}, shifts=[], payroll=[], proof={})
    for offset in range(0, len(ids), 400):
        chunk = ids[offset : offset + 400]
        marks = ",".join("?" for _ in chunk)
        for table, key, sort in [
            ("territories", "zone", ""),
            ("plans", "contract", ""),
            ("shifts", "shifts", " ORDER BY start"),
            ("payroll", "payroll", " ORDER BY month DESC"),
            ("certificates", "proof", ""),
        ]:
            fields = "worker,rev,checkby" if key == "proof" else "*"
            for row in many(
                c,
                f"SELECT {fields} FROM {table} WHERE worker IN ({marks})" + sort,
                *chunk,
            ):
                w = index[row["worker"]]
                if sort:
                    w[key].append(row)
                elif key != "proof":
                    w[key] = row
                elif row["rev"] == w["rev"]:
                    w[key] = dict(rev=row["rev"], checkby=row["checkby"])
    return v


def extra(c, a, op, d):
    admin = a["kind"] == "admin"
    if op == "parse":
        import market

        text = string(d.get("text"), 180)
        prior = d.get("context")
        result = understand(text, day(), prior)
        if DEMO and get(
            c, "SELECT name FROM services WHERE name=?", market.SERVICES[0]
        ):
            result = market.resolve(
                result, text, prior if isinstance(prior, dict) else None
            )
        from search_ai import enrich

        return enrich(
            result,
            text,
            {row[0] for row in c.execute("SELECT name FROM services WHERE live=1")},
            prior,
        )
    if op == "draft":
        o = order(c, a, d.get("id"))
        check(o["rev"] == d.get("rev"), "版本已变化", 409)
        c.execute(
            "INSERT OR REPLACE INTO saved VALUES(?,?,?,?)",
            (a["id"], o["id"], o["rev"], string(d.get("body", ""), 300, False)),
        )
        return {}
    if op == "preview":
        w = sch.scope(c, a, d, False)
        return sch.payroll(c, w["id"], string(d.get("month"), 7))
    if op in ("plan", "attendance", "wages"):
        r = getattr(sch, op)(c, a, d)
        log(
            c,
            a["id"],
            op,
            {k: d.get(k) for k in ["worker", "id", "month", "state", "status", "rev"]},
        )
        return r
    if op == "settle":
        return acc.settle(c, a, d)
    if op == "callback":
        check(admin, "仅平台", 403)
        return acc.callback(c, a["id"], d)
    if op == "zone":
        w = sch.scope(c, a, d)
        areas = string(d.get("areas", ""), 180, False).replace("，", ",")
        lat, lon = d.get("lat"), d.get("lng")
        if lat is not None or lon is not None:
            check(
                type(lat) in (float, int)
                and type(lon) in (float, int)
                and abs(lat) <= 90
                and abs(lon) <= 180
            )
        c.execute(
            "INSERT OR REPLACE INTO territories VALUES(?,?,?,?)",
            (w["id"], areas, lat, lon),
        )
    elif op == "proof":
        w = sch.scope(c, a, d, False)
        row = get(
            c, "SELECT * FROM certificates WHERE worker=? AND rev=?", w["id"], w["rev"]
        )
        check(row, "附件不存在")
        return dict(base64=base64.b64encode(row["document"]).decode(), mime=row["mime"])
    elif op == "precheck":
        w = sch.scope(c, a, d)
        check(
            a["kind"] == "lead"
            and w["review"] == "待审核"
            and d.get("rev") == w["rev"],
            "需要本机构复核当前版本",
            403,
        )
        check(
            c.execute(
                "UPDATE certificates SET checkby=? WHERE worker=? AND rev=? AND checkby IS NULL",
                (a["id"], w["id"], w["rev"]),
            ).rowcount,
            "请先提交证件或勿重复操作",
        )
    elif op == "transfer":
        check(admin, "仅平台", 403)
        w = sch.scope(c, a, d)
        team = string(d.get("team"), 24)
        check(
            not sch.active(c, w["id"])
            and not get(
                c,
                "SELECT id FROM orders WHERE worker=? AND state IN ('售后中','处理中','退款中')",
                w["id"],
            ),
            "先交接在途任务",
        )
        check(
            not get(c, "SELECT worker FROM plans WHERE worker=?", w["id"]),
            "请先处理长期合同",
        )
        c.execute("UPDATE workers SET team=? WHERE id=?", (team, w["id"]))
        c.execute("UPDATE accounts SET team=? WHERE id=?", (team, str(w["id"])))
        c.execute("DELETE FROM sessions WHERE account=?", (str(w["id"]),))
    elif op == "policy":
        check(admin, "仅平台", 403)
        team = string(d.get("team"), 24)
        x, y = [number(d.get(k), 0, 10000) for k in ["agency", "platform"]]
        check(x + y <= 10000, "总分佣不可超过 100%")
        before = get(c, "SELECT * FROM policy WHERE team=?", team)
        c.execute("INSERT OR REPLACE INTO policy VALUES(?,?,?)", (team, x, y))
        log(c, a["id"], "费率变更", dict(before=before, after=[team, x, y]))
        return {}
    elif op == "catalog":
        check(admin, "仅平台", 403)
        service = string(d.get("service"))
        price = get(c, "SELECT fee FROM services WHERE name=?", service)
        check(price, "未知服务")
        c.execute(
            "INSERT OR REPLACE INTO catalog VALUES(?,?,?,?,?)",
            (
                service,
                string(d.get("details"), 300),
                string(d.get("excluded"), 300),
                number(d.get("urgent"), 0, 9999999),
                number(d.get("discount"), 0, price["fee"] - 1),
            ),
        )
    else:
        raise Reject("未知操作")
    log(c, a["id"], op, {k: d.get(k) for k in ["worker", "team", "service", "rev"]})
    return {}
