"""Isolated public trial. Never point the public listener at a workstation DB."""

import os
import re
import tempfile


def start(serve=None):
    host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
    if os.getenv("RENDER") != "true" or not re.fullmatch(
        r"[a-z0-9][a-z0-9-]*\.onrender\.com", host
    ):
        raise RuntimeError("Expected a Render web service hostname")
    with tempfile.TemporaryDirectory(prefix="helin-trial-") as tmp:
        os.environ.update(
            DEMO_DB=os.path.join(tmp, "trial.db"),
            HELIN_DEMO="1",
            HELIN_ORIGIN="https://" + host,
            HELIN_SECURE_COOKIE="1",
        )
        for key in ("WX_APPID", "WX_SECRET", "HELIN_ADMIN", "HELIN_QA_PASSWORD"):
            os.environ.pop(key, None)
        import server
        from market import expand

        server.setup()
        with server.session() as db:
            expand(db)
        (serve or server.serve)("0.0.0.0", preview_handler(server))


def preview_handler(server):
    class Trial(server.Handler):
        def log_request(self, code="-", size="-"):
            # Never record query strings or invitation URLs.
            pass

        def do_GET(self):
            if self.path == "/healthz":
                return self.send(200, {"ready": True})
            if self.path.split("?")[0] == "/":
                try:
                    self.server.origin(self.headers)
                except server.Reject as exc:
                    return self.send(exc.status, {})
                page = (server.ROOT / "web/login.html").read_text(encoding="utf8")
                page = page.replace(
                    '<p id="help">',
                    '<button class="soft full" id="trial" type="button">免注册体验顾客端</button>'
                    "<p>云端临时体验 · 请仅使用虚构信息和独立测试密码。服务重启将清空数据。</p>"
                    '<p id="help">',
                )
                return self.send(200, page.encode(), "text/html; charset=utf-8")
            super().do_GET()

        def do_POST(self):
            if server.unquote(self.path[5:]) in ("upload", "chunk", "cert", "wxBind"):
                return self.send(403, {"error": "公开体验环境不接收文件或微信绑定"})
            super().do_POST()

    return Trial


if __name__ == "__main__":
    start()
