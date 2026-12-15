"""One user-approved reminder for the next order state change. Never send chat content."""

from domain import *
from urllib.parse import urlencode
from urllib.request import urlopen
import re


def template():
    if DEMO or not all(
        os.getenv(k)
        for k in (
            "WX_APPID",
            "WX_SECRET",
            "WX_TEMPLATE",
            "WX_SERVICE_FIELD",
            "WX_STATE_FIELD",
        )
    ):
        return ""
    if not all(
        re.fullmatch(r"thing[0-9]+", os.environ[k])
        for k in ("WX_SERVICE_FIELD", "WX_STATE_FIELD")
    ):
        return ""
    return os.environ["WX_TEMPLATE"]


def arm(c, a, oid, openid):
    order(c, a, oid)
    check(
        template()
        and get(c, "select id from accounts where id=? and wx=?", a["id"], sha(openid)),
        "请先绑定当前微信",
        403,
    )
    c.execute(
        "INSERT OR REPLACE INTO notices(actor,oid,recipient,state,expires) VALUES(?,?,?,'armed',?)",
        (a["id"], oid, openid, now() + 86400),
    )
    return {}


def send(row):
    auth = urlencode(
        dict(
            grant_type="client_credential",
            appid=os.environ["WX_APPID"],
            secret=os.environ["WX_SECRET"],
        )
    )
    with urlopen("https://api.weixin.qq.com/cgi-bin/token?" + auth, timeout=5) as resp:
        token = json.load(resp)["access_token"]
    payload = dict(
        touser=row["recipient"],
        template_id=template(),
        page="pages/home/index",
        data={
            os.environ["WX_SERVICE_FIELD"]: dict(value=row["service"][:20]),
            os.environ["WX_STATE_FIELD"]: dict(value=row["status"][:20]),
        },
    )
    with urlopen(
        "https://api.weixin.qq.com/cgi-bin/message/subscribe/send?"
        + urlencode(dict(access_token=token)),
        json.dumps(payload).encode(),
        timeout=6,
    ) as resp:
        return json.load(resp).get("errcode") == 0


def pump():
    if not template():
        return
    with session() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM notices WHERE expires<=?", (now(),))
        row = get(c, "select * from notices where state='pending' order by id limit 1")
        if not row:
            return
        actor = get(
            c,
            "select id,kind,team from accounts where id=? and active and wx=?",
            row["actor"],
            sha(row["recipient"]),
        )
        o = get(c, JOIN + "WHERE o.id=?", row["oid"])
        c.execute("delete from notices where id=?", (row["id"],))
        if not actor or not allowed(actor, o):
            return
    try:
        result = send(row)
    except (OSError, ValueError, KeyError):
        result = False
    with session() as c:
        log(
            c,
            row["actor"],
            "订阅消息送达接口成功" if result else "订阅发送失败，请重新订阅",
            row["oid"],
        )
