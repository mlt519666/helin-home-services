"""Production-facing functions are intentionally bound only to loopback."""

from http.server import BaseHTTPRequestHandler
from urllib.parse import unquote
import socket, threading
import gateway, access, transport
from transport import ThreadingHTTPServer
from domain import *

dispatch = gateway.handle


class Handler(BaseHTTPRequestHandler):
    server_version = "Helin"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(25)

    def send(self, status, data, mime="application/json", cookie=None, location=None):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        if status in (429, 503):
            self.send_header("Retry-After", "3")
        if cookie is not None:
            self.send_header(
                "Set-Cookie", transport.cookie(cookie, getattr(self, "remember", False))
            )
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        try:
            self.server.origin(self.headers)
        except Reject as e:
            return self.send(e.status, {})
        if path == "/healthz":
            try:
                with session() as db:
                    db.execute("SELECT rev FROM snapshot_key WHERE id=1").fetchone()
            except sqlite3.Error:
                return self.send(503, {"ready": False})
            return self.send(200, {"ready": True})
        if path in access.PATHS.values():
            try:
                actor = dispatch("who", {}, transport.browser_session(self.headers))
            except Reject:
                return self.send(303, b"", location="/")
            if path != access.PATHS[actor["kind"]]:
                return self.send(303, b"", location=access.PATHS[actor["kind"]])
            name = "index.html"
        elif path == "/":
            return self.login_page()
        elif path in [
            "/app.js",
            "/login.js",
            "/style.css",
            "/room.svg",
            "/advanced.js",
            "/portal.js",
        ]:
            name = path[1:]
        else:
            return self.send(404, {})
        mime = {
            "js": "text/javascript",
            "css": "text/css",
            "html": "text/html; charset=utf-8",
            "svg": "image/svg+xml",
        }[name.split(".")[-1]]
        return self.send(200, (ROOT / "web" / name).read_bytes(), mime)

    def login_page(self):
        return self.send(
            200, (ROOT / "web/login.html").read_bytes(), "text/html; charset=utf-8"
        )

    def do_POST(self):
        acquired = False
        try:
            self.server.origin(self.headers)
            check(
                self.path.startswith("/api/")
                and self.headers.get_content_type() == "application/json"
            )
            op = unquote(self.path[5:])
            check(
                len(self.headers.get_all("Content-Length", [])) == 1
                and not self.headers.get("Transfer-Encoding")
            )
            n = int(self.headers["Content-Length"])
            check(
                0
                < n
                <= (
                    {
                        "upload": 750000,
                        "cert": 7100000,
                        "chatImage": 7100000,
                        "chunk": 750000,
                        "book": 32768,
                    }.get(op, 16384)
                ),
                "请求过大，请分片上传",
                413,
            )
            is_web = self.headers.get("X-Helin-Web") == "1"
            token = (
                transport.browser_session(self.headers)
                if is_web
                else self.headers.get("Authorization", "").removeprefix("Bearer ")
            )
            if op in ("login", "register", "password", "wxLogin"):
                self.server.throttle(("auth", self.client_address[0]), 32, 60)
            elif op not in ("init",):
                self.server.throttle(("op", sha(token)), 180, 10)
            if op in (
                "upload",
                "chunk",
                "cert",
                "file",
                "proof",
                "chatImage",
                "chatFile",
            ):
                dispatch("who", {}, token)
                acquired = self.server.media_slots.acquire(timeout=2)
                check(acquired, "附件服务繁忙", 503)
            d = json.loads(self.rfile.read(n), parse_constant=lambda x: float("bad"))
            check(isinstance(d, dict))
            if op in ("login", "register"):
                self.server.throttle(("account", access.username(d)), 8, 60)
            result = dispatch(
                op, d, token, http=True, expected=self.headers.get("X-Helin-Actor")
            )
            if op in ("file", "chatFile"):
                return self.send(200, *result)
            cookie = None
            if is_web:
                if op in ("login", "wxLogin"):
                    cookie = result.pop("token")
                    self.remember = d.get("remember") is True
                if op in ["logout", "password"]:
                    cookie = ""
            return self.send(200, result, cookie=cookie)
        except Reject as e:
            self.send(e.status, dict(error=str(e)))
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            self.send(400, dict(error="请求格式错误"))
        except sqlite3.IntegrityError:
            self.send(409, dict(error="数据冲突，请刷新后重试"))
        except sqlite3.Error:
            self.send(503, dict(error="数据库异常，请核对后重试"))
        except (socket.timeout, BrokenPipeError, ConnectionResetError):
            pass
        finally:
            if acquired:
                self.server.media_slots.release()


def serve(bind, handler):
    def sweep():
        import time

        while True:
            time.sleep(5)
            try:
                with gateway.write_lock, session() as db:
                    db.execute("BEGIN IMMEDIATE")
                    expire(db)
                    db.execute("DELETE FROM sessions WHERE expires<=?", (now(),))
                    db.execute("DELETE FROM parts WHERE at<?", (now() - 86400,))
            except sqlite3.Error:
                continue
            try:
                gateway.notices.pump()
            except sqlite3.Error:
                continue

    threading.Thread(target=sweep, daemon=True).start()
    ThreadingHTTPServer((bind, int(os.getenv("PORT", "8795"))), handler).serve_forever()


if __name__ == "__main__":
    setup()
    if DEMO and os.getenv("HELIN_MARKET", "1") == "1":
        from market import expand

        with session() as db:
            expand(db)
    if not DEMO and os.getenv("HELIN_ORIGIN"):
        check(
            os.environ["HELIN_ORIGIN"].startswith("https://") and transport.secure,
            "外部域名必须使用 HTTPS 和 Secure Cookie",
        )
    check(not (DEMO and os.getenv("HELIN_ORIGIN")), "演示库不能绑定外部域名")
    container = os.getenv("HELIN_CONTAINER") == "1"
    if container:
        check(
            not DEMO
            and os.getenv("HELIN_ORIGIN", "").startswith("https://")
            and transport.secure,
            "容器仅用于已配置 HTTPS 的私有服务",
        )
    serve("0.0.0.0" if container else "127.0.0.1", Handler)
