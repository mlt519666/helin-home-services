"""Channel-independent payment/refund requests. No merchant keys or live transfer."""

from domain import order, check, get, string


def prepare(c, actor, op, data):
    if op == "paymentIntent":
        o = order(c, actor, data.get("id"))
        check(
            actor["kind"] == "user" and o["client"] == actor["id"], "仅限本人订单", 403
        )
        check(
            o["state"] == "已完成"
            and o["fee"] > 0
            and not get(c, "select oid from collections_log where oid=?", o["id"]),
            "此订单不可重复收款",
            409,
        )
        return dict(
            action="payment",
            order=o["id"],
            amount=o["fee"],
            currency="CNY",
            description=o["service"],
            enabled=False,
        )
    check(actor["kind"] == "admin", "无退款权限", 403)
    row = get(c, "select * from returns where id=?", string(data.get("ref"), 64))
    check(row and row["state"] in ("待回执", "失败待重试"), "请核对退款状态", 409)
    o = order(c, actor, row["oid"])
    check(
        o["state"] == "退款中" and 0 < row["amount"] <= o["fee"],
        "金额或订单状态不符",
        409,
    )
    return dict(
        action="refund",
        ref=row["id"],
        order=o["id"],
        amount=row["amount"],
        total=o["fee"],
        currency="CNY",
        enabled=False,
    )
