"""Free instance. Shared, invite-controlled accounts and separate visitor workspaces."""

import json, os, re, tempfile, threading, time, secrets, shutil
from pathlib import Path
from http.cookies import SimpleCookie
from contextlib import contextmanager

ROLES = {
    "user": "免注册体验顾客端",
    "1": "应急员工",
    "4": "长期员工",
    "lead": "机构负责人",
    "admin": "管理后台",
}
SPACE = "__Host-helin-space"


class Spaces:
    def __init__(self, root):
        self.root = Path(root)
        self.lock = threading.Lock()
        self.active = {}
        self.template = self.root / "base.db"

    @contextmanager
    def open(self, key, create):
        import domain

        with self.lock:
            now = time.monotonic()
            for k, (path, last, refs) in list(self.active.items()):
                if refs == 0 and now - last > 3600:
                    for suffix in ("", "-wal", "-shm"):
                        Path(str(path) + suffix).unlink(missing_ok=True)
                    del self.active[k]
            if key not in self.active:
                domain.check(create, "体验已过期，请重新进入", 401)
                domain.check(len(self.active) < 48, "体验区繁忙，请稍后再试", 503)
                key = secrets.token_urlsafe(32)
                path = self.root / (secrets.token_hex(16) + ".db")
                shutil.copyfile(self.template, path)
                self.active[key] = [path, now, 0]
            item = self.active[key]
            item[2] += 1
        reset = domain.trial_path.set(item[0])
        try:
            yield key
        finally:
            domain.trial_path.reset(reset)
            with self.lock:
                item[1] = time.monotonic()
                item[2] -= 1


def size(path):
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def start(serve=None):
    host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
    if os.getenv("RENDER") != "true" or not re.fullmatch(
        r"[a-z0-9][a-z0-9-]*\.onrender\.com", host
    ):
        raise RuntimeError("Expected a Render web service hostname")
    with tempfile.TemporaryDirectory(prefix="helin-trial-") as tmp:
        os.environ.update(
            DEMO_DB=os.path.join(tmp, "shared.db"),
            HELIN_DEMO="1",
            HELIN_ORIGIN="https://" + host,
            HELIN_SECURE_COOKIE="1",
        )
        for key in ("WX_APPID", "WX_SECRET", "HELIN_ADMIN", "HELIN_QA_PASSWORD"):
            os.environ.pop(key, None)
        import server, fixture, market, sqlite3
        from contextlib import closing

        spaces = Spaces(tmp)
        fixture.seed()
        with server.session() as db:
            market.expand(db)
            db.execute("DELETE FROM sessions")
            db.commit()
            with closing(sqlite3.connect(spaces.template)) as dest:
                db.backup(dest)
            # Only SHA-256 verifiers are deployed. Raw codes stay on the owner's computer.
            manifest = server.ROOT / "activation-hashes.txt"
            if manifest.exists() and host == "helin-home-services.onrender.com":
                for line in manifest.read_text(encoding="utf8").splitlines():
                    actor, digest = line.split()
                    db.execute(
                        "UPDATE accounts SET secret=? WHERE id=?", (digest, actor)
                    )
                    db.execute(
                        "INSERT INTO invitations VALUES(?,?)",
                        (actor, server.now() + 30 * 86400),
                    )
        (serve or server.serve)("0.0.0.0", preview_handler(server, spaces))


def preview_handler(server, spaces):
    class Trial(server.Handler):
        def log_request(self, code="-", size="-"):
            pass

        def login_page(self):
            page = (server.ROOT / "web/login.html").read_text(encoding="utf8")
            cards = "".join(
                f'<button type="button" class="soft" data-trial="{actor}">{label}</button>'
                for actor, label in ROLES.items()
            )
            page = page.replace(
                '<p id="help">',
                '<p>独立体验区 · 退出后可在此切换身份，同一浏览器共享样例订单。</p><div id="trial" class="trials">'
                + cards
                + '</div><p>免费云端 · 仅用虚构资料。重启清空账号与数据，独立体验区闲置一小时释放。</p><p id="help">',
            )
            return self.send(200, page.encode(), "text/html; charset=utf-8")

        def end_headers(self):
            if hasattr(self, "space_key"):
                age = "; Max-Age=2592000" if self.remember else ""
                self.send_header(
                    "Set-Cookie",
                    f"{SPACE}={self.space_key}; Path=/; HttpOnly; Secure; SameSite=Strict"
                    + age,
                )
            super().end_headers()

        def which(self):
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            return cookies[SPACE].value if SPACE in cookies else ""

        def do_GET(self):
            if self.path == "/healthz":
                return self.send(200, {"ready": True})
            token = server.transport.browser_session(self.headers)
            if token.startswith("trial-"):
                try:
                    with spaces.open(self.which(), False):
                        return super().do_GET()
                except server.Reject:
                    return (
                        self.send(303, b"", cookie="", location="/")
                        if self.path != "/"
                        else self.login_page()
                    )
            return super().do_GET()

        def do_POST(self):
            try:
                self.server.origin(self.headers)
                op = server.unquote(self.path[5:])
                web = self.headers.get("X-Helin-Web") == "1"
                if self.path == "/api/trial":
                    server.check(
                        web
                        and self.headers.get_content_type() == "application/json"
                        and not self.headers.get("Transfer-Encoding")
                        and len(self.headers.get_all("Content-Length", [])) == 1
                    )
                    n = int(self.headers["Content-Length"])
                    server.check(0 < n <= 512)
                    d = json.loads(self.rfile.read(n))
                    server.check(isinstance(d, dict) and d.get("actor") in list(ROLES))
                    self.server.throttle(("trial", self.client_address[0]), 40, 60)
                    with spaces.open(self.which(), True) as key, server.session() as db:
                        actor = d["actor"]
                        db.execute("BEGIN IMMEDIATE")
                        server.expire(db)
                        self.remember = d.get("remember") is True
                        result = server.access.issue(db, actor, self.remember)
                        original = result.pop("token")
                        token = "trial-" + original
                        db.execute(
                            "UPDATE sessions SET token=? WHERE token=?",
                            (server.sha(token), server.sha(original)),
                        )
                        db.commit()
                        self.space_key = key
                        return self.send(200, result, cookie=token)
                if op in ("chunk", "upload", "cert", "chatImage"):
                    self.server.throttle(("files", self.client_address[0]), 120, 60)
                    used = sum(size(f) for f in spaces.root.iterdir())
                    server.check(used < 384 * 1024**2, "免费实例附件容量已满", 413)
                if op == "wxBind":
                    return self.send(403, {"error": "体验站未接入微信绑定"})
                if (
                    web
                    and server.transport.browser_session(self.headers).startswith(
                        "trial-"
                    )
                    and op not in ("register", "login")
                ):
                    with spaces.open(self.which(), False):
                        return super().do_POST()
                return super().do_POST()
            except server.Reject as exc:
                return self.send(exc.status, {"error": str(exc)})
            except (ValueError, KeyError, TypeError):
                return self.send(400, {"error": "请检查参数"})

    return Trial


if __name__ == "__main__":
    start()
