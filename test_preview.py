"""Test the cloud entry point in a fresh process with an ephemeral loopback listener."""

import os, json, subprocess, sys, unittest, secrets
from http.client import HTTPConnection


class Preview(unittest.TestCase):
    def test_cloud_trial(self):
        subprocess.run([sys.executable, __file__, "probe"], check=True, timeout=40)


def probe():
    host = "trial-test.onrender.com"
    os.environ.update(RENDER="true", RENDER_EXTERNAL_HOSTNAME=host, PORT="0")
    import render_preview, threading

    # Imports must follow the environment setup in the real entry point.
    def serve(bind, handler):
        import server

        assert bind == "0.0.0.0"
        with server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as httpd:
            threading.Thread(target=httpd.serve_forever, daemon=True).start()

            def request(path, args=None, cookie="", origin="https://" + host):
                conn = HTTPConnection("127.0.0.1", httpd.server_port, timeout=10)
                conn.request(
                    "GET" if args is None else "POST",
                    path,
                    None if args is None else json.dumps(args),
                    {
                        "Host": host,
                        "Origin": origin,
                        "Content-Type": "application/json",
                        "X-Helin-Web": "1",
                        "Cookie": cookie,
                    },
                )
                r = conn.getresponse()
                out = r.status, r.read(), r.getheader("Set-Cookie")
                conn.close()
                return out

            try:
                assert request("/healthz")[0] == 200
                assert b'id="trial"' in request("/")[1]
                assert request("/admin")[0] == 303
                assert (
                    request("/api/register", {}, origin="https://example.invalid")[0]
                    == 403
                )
                d = dict(
                    username="test_guest",
                    password=secrets.token_urlsafe(16),
                    kind="user",
                )
                assert request("/api/register", d)[0] == 200
                code, body, cookie = request("/api/login", d)
                assert (
                    code == 200
                    and "Secure" in cookie
                    and "HttpOnly" in cookie
                    and "token" not in json.loads(body)
                )
                cookie = cookie.split(";")[0]
                assert request("/customer", cookie=cookie)[0] == 200
                view = json.loads(request("/api/view", {}, cookie)[1])
                assert (
                    len(view["services"]) == 104
                    and not view["orders"]
                    and not view["staff"]
                )
                assert request("/api/upload", {}, cookie)[0] == 403
            finally:
                httpd.shutdown()

    render_preview.start(serve)


if __name__ == "__main__":
    probe()
