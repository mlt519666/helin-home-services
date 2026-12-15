"""禾邻本地应用入口。只绑定 IPv4 回环地址。"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlencode
from urllib.request import urlopen
from operations import run
from domain import *


def identity(d):
    code = d.get("wxcode")
    if not code:
        return None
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
    except Exception:
        raise Reject("微信服务暂不可用", 503)
    check(wx, "微信登录失败", 403)
    return sha(wx)


def login(c, d, wx):
    if wx:
        a = get(c, "SELECT * FROM accounts WHERE wx=?", wx)
        if not a and d.get("secret"):
            a = get(
                c,
                "SELECT * FROM accounts WHERE secret=? AND wx IS NULL AND kind!='admin'",
                sha(string(d["secret"])),
            )
            check(a, "邀请无效", 403)
            c.execute("UPDATE accounts SET wx=?,secret=NULL WHERE id=?", (wx, a["id"]))
        elif not a:
            ident = secrets.token_hex(8)
            c.execute(
                "INSERT INTO accounts(id,name,kind,team,wx) VALUES(?,'微信顾客','user','',?)",
                (ident, wx),
            )
            a = get(c, "SELECT * FROM accounts WHERE id=?", ident)
    elif d.get("secret"):
        a = get(c, "SELECT * FROM accounts WHERE secret=?", sha(string(d["secret"])))
    else:
        check(DEMO, "请输入登录密钥", 403)
        a = get(c, "SELECT * FROM accounts WHERE id=?", string(d.get("role")))
    check(a and a["active"], "登录失败或账号已停用", 403)
    token = secrets.token_urlsafe(32)
    c.execute("DELETE FROM sessions WHERE expires<=?", (now(),))
    c.execute(
        "INSERT INTO sessions VALUES(?,?,?)", (sha(token), a["id"], now() + 28800)
    )
    return dict(token=token, role=a["id"], kind=a["kind"])


def dispatch(op, d, token=""):
    check(isinstance(d, dict))
    if op == "init":
        with session() as c:
            return dict(
                demo=DEMO,
                wx=bool(os.getenv("WX_APPID") and os.getenv("WX_SECRET")),
                roles=many(
                    c,
                    "SELECT id,name,kind FROM accounts WHERE active ORDER BY CASE id WHEN 'user' THEN 0 WHEN 'admin' THEN 1 WHEN 'lead' THEN 2 ELSE 3 END,id",
                )
                if DEMO
                else [],
            )
    wx = identity(d) if op == "login" else None
    with session() as c:
        c.execute("BEGIN IMMEDIATE")
        if op == "login":
            return login(c, d, wx)
        a = get(
            c,
            "SELECT a.id,a.name,a.kind,a.team FROM sessions s JOIN accounts a ON s.account=a.id WHERE s.token=? AND s.expires>? AND a.active",
            sha(token),
            now(),
        )
        check(a, "请重新登录", 401)
        if op == "logout":
            c.execute("DELETE FROM sessions WHERE token=?", (sha(token),))
            return {}
        expire(c)
        return run(c, a, op, d)


class Handler(BaseHTTPRequestHandler):
    def send(self, status, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def setup(self):
        super().setup()
        self.connection.settimeout(65)

    def do_GET(self):
        files = {
            "/": "index.html",
            "/app.js": "app.js",
            "/advanced.js": "advanced.js",
            "/style.css": "style.css",
            "/room.svg": "room.svg",
        }
        if self.path not in files:
            return self.send(404, {})
        f = files[self.path]
        self.send(
            200,
            (ROOT / "web" / f).read_bytes(),
            {
                "html": "text/html; charset=utf-8",
                "css": "text/css",
                "js": "text/javascript",
                "svg": "image/svg+xml",
            }[f.split(".")[-1]],
        )

    def do_POST(self):
        try:
            check(
                self.path.startswith("/api/")
                and self.headers.get("Content-Type", "").startswith("application/json")
            )
            op = unquote(self.path[5:])
            n = int(self.headers.get("Content-Length", 0))
            check(
                0
                < n
                <= (
                    71 * 1024**2
                    if op in ("upload", "cert")
                    else (750000 if op == "chunk" else 16384)
                ),
                "请求过大",
                413,
            )
            result = dispatch(
                op,
                json.loads(self.rfile.read(n)),
                self.headers.get("Authorization", "").removeprefix("Bearer "),
            )
            if op == "file":
                self.send(200, *result)
            else:
                self.send(200, result)
        except Reject as e:
            self.send(e.status, dict(error=str(e)))
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            self.send(400, dict(error="请求格式错误"))
        except sqlite3.IntegrityError:
            self.send(409, dict(error="数据冲突，请刷新后重试"))
        except sqlite3.Error:
            self.send(503, dict(error="数据库异常，请核对后重试"))


if __name__ == "__main__":
    setup()
    ThreadingHTTPServer(
        ("127.0.0.1", int(os.getenv("PORT", "8785"))), Handler
    ).serve_forever()
