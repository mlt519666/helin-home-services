"""Test the cloud entry point in a fresh process with an ephemeral loopback listener."""

import os, json, subprocess, sys, unittest, secrets
from http.client import HTTPConnection


class Preview(unittest.TestCase):
    def test_cloud_trial(self):
        subprocess.run([sys.executable, __file__, "probe"], check=True, timeout=90)


def probe():
    host = "helin-home-services.onrender.com"
    os.environ.update(RENDER="true", RENDER_EXTERNAL_HOSTNAME=host, PORT="0")
    import render_preview, threading

    # Imports must follow the environment setup in the real entry point.
    def serve(bind, handler):
        import server

        with server.session() as db:
            assert db.execute("SELECT count(*) FROM invitations").fetchone()[0] == 2008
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
                out = (
                    r.status,
                    r.read(),
                    "; ".join(
                        x.split(";")[0] for x in r.headers.get_all("Set-Cookie", [])
                    )
                    if path == "/api/trial"
                    else r.getheader("Set-Cookie"),
                )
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
                    remember=True,
                    password=secrets.token_urlsafe(16),
                    kind="user",
                )
                assert request("/api/register", d)[0] == 200
                code, body, cookie = request("/api/login", d)
                assert (
                    code == 200
                    and "Max-Age=2592000" in cookie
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
                assert request("/api/logout", {}, cookie)[0] == 200
                assert request("/api/who", {}, cookie)[0] == 401
                code, _, temp = request("/api/login", d | dict(remember=False))
                assert code == 200 and "Max-Age" not in temp
                assert request("/api/trial", {"actor": "unknown"})[0] == 400
                code, _, admin = request("/api/trial", {"actor": "admin"})
                assert code == 200
                data = json.loads(request("/api/view", {}, admin)[1])
                assert (
                    len(data["staff"]) == 2005
                    and len(data["accounts"]) == 2008
                    and len(data["orders"]) == 10
                )
                assert (
                    request(
                        "/api/price", dict(name="冰箱清洗", fee=11100, on=1), admin
                    )[0]
                    == 200
                )
                other = request("/api/trial", {"actor": "user"})[2]
                assert (
                    json.loads(request("/api/view", {}, other)[1])["fees"]["冰箱清洗"]
                    != 11100
                )
                assert request("/api/who", {}, admin.split(";")[0])[0] == 401
                for who in ["1", "4", "lead", "user"]:
                    code, _, trial = request("/api/trial", dict(actor=who), admin)
                    assert code == 200
                    view = json.loads(request("/api/view", {}, trial)[1])
                    assert view["me"]["id"] == who and view["fees"]["冰箱清洗"] == 11100
                    assert request("/api/logout", {}, trial)[0] == 200
                    assert request("/api/who", {}, trial)[0] == 401
                assert (
                    json.loads(request("/api/view", {}, temp.split(";")[0])[1])["fees"][
                        "冰箱清洗"
                    ]
                    != 11100
                )
            finally:
                httpd.shutdown()

    render_preview.start(serve)


if __name__ == "__main__":
    probe()
