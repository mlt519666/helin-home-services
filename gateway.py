from domain import *
import domain, notices
import access, threading
from collections import OrderedDict
from contextlib import nullcontext
from operations import run
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import URLError

write_lock = threading.Lock()
cache_lock = threading.Lock()
snapshots = OrderedDict()


def wx_openid(code):
    app = os.getenv("WX_APPID")
    secret = os.getenv("WX_SECRET")
    check(app and secret, "服务端未配置微信登录")
    params = urlencode(
        dict(
            appid=app,
            secret=secret,
            js_code=string(code, 256),
            grant_type="authorization_code",
        )
    )
    try:
        with urlopen(
            "https://api.weixin.qq.com/sns/jscode2session?" + params, timeout=6
        ) as r:
            wx = json.load(r).get("openid")
    except (URLError, ValueError, TimeoutError):
        raise Reject("微信服务暂不可用", 503)
    check(wx, "微信登录失败", 403)
    return wx


def wx_identity(code):
    return sha(wx_openid(code))


def verify(c, token):
    actor = get(
        c,
        "SELECT a.id,a.name,a.kind,a.team FROM sessions s JOIN accounts a ON s.account=a.id WHERE s.token=? AND s.expires>? AND a.active",
        sha(token),
        now(),
    )
    check(actor, "请重新登录", 401)
    return actor


def cached_view(c, a):
    key = (
        c.execute("PRAGMA database_list").fetchone()[2],
        a["id"],
        a["kind"],
        a["team"],
        c.execute("SELECT rev FROM snapshot_key").fetchone()[0],
        local().isoformat()[:16],
    )
    with cache_lock:
        if key in snapshots:
            return snapshots[key]
        raw = json.dumps(
            run(c, a, "view", {}),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode()
        # A large scoped directory can exceed 1 MiB. Keep a fixed global payload budget.
        if len(raw) <= 4 * 1024**2:
            snapshots[key] = raw
            while (
                len(snapshots) > 32 or sum(map(len, snapshots.values())) > 32 * 1024**2
            ):
                snapshots.popitem(last=False)
        return raw


def handle(op, d, token="", http=False, expected=None):
    check(isinstance(d, dict))
    if op == "init":
        return dict(
            demo=DEMO,
            wx=bool(os.getenv("WX_APPID") and os.getenv("WX_SECRET")),
            roles=[],
            template=notices.template(),
        )
    if op in ("login", "register"):
        with session() as c:
            return access.authenticate(c, op, d)
    if op == "subscribe":
        with session() as c:
            a = verify(c, token)
            order(c, a, d.get("id"))
            check(notices.template(), "未开启订阅")
        openid = wx_openid(d.get("wxcode"))
        with session() as c:
            c.execute("BEGIN IMMEDIATE")
            return notices.arm(c, verify(c, token), d.get("id"), openid)
    if op == "wxLogin":
        wx = wx_identity(d.get("wxcode"))
        with session() as c:
            c.execute("BEGIN IMMEDIATE")
            a = get(
                c, "SELECT id FROM accounts WHERE wx=? AND active AND kind!='admin'", wx
            )
            check(a, "请先用密码登录并绑定微信", 403)
            return access.issue(c, a["id"], d.get("remember") is True)
    if op == "wxBind":
        with session() as c:
            verify(c, token)
        wx = wx_identity(d.get("wxcode"))
        with session() as c:
            c.execute("BEGIN IMMEDIATE")
            a = verify(c, token)
            check(a["kind"] != "admin", "仅小程序身份可绑定", 403)
            check(
                c.execute(
                    "UPDATE accounts SET wx=? WHERE id=? AND (wx IS NULL OR wx=?)",
                    (wx, a["id"], wx),
                ).rowcount,
                "账号已有绑定",
                409,
            )
            return {}
    if op == "password":
        with session() as c:
            a = verify(c, token)
            return access.change_password(c, a["id"], d.get("old"), d.get("password"))
    read = op in (
        "view",
        "version",
        "paymentIntent",
        "refundIntent",
        "match",
        "parse",
        "alternatives",
        "file",
        "chatFile",
        "since",
        "proof",
        "preview",
        "who",
    )
    with nullcontext() if read else write_lock, session() as c:
        if not read:
            c.execute("BEGIN IMMEDIATE")
        a = verify(c, token)
        if expected:
            check(a["id"] == expected, "登录身份已变更，请重新登录", 401)
        if read:
            if op in ("view", "version", "match", "alternatives") and get(
                c,
                "SELECT id FROM orders WHERE state='待接单' AND deadline>0 AND deadline<=? LIMIT 1",
                domain.now(),
            ):
                with write_lock:
                    c.execute("BEGIN IMMEDIATE")
                    expire(c)
                    c.commit()
            c.execute("BEGIN")
            a = verify(c, token)
        else:
            expire(c)
        if op == "who":
            return a
        if op == "logout":
            c.execute("DELETE FROM sessions WHERE token=?", (sha(token),))
            return {}
        if http and op == "view":
            return cached_view(c, a)
        return run(c, a, op, d)
