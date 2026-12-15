"""Local registration, authorization, cache scope, and suggestion regression checks."""

import os, secrets, threading, unittest, json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from datetime import date
import test_server, domain, gateway, access, intelligence
from domain import Reject, session, get
from server import dispatch


class Access(unittest.TestCase):
    setUp = test_server.Tests.setUp
    call = test_server.Tests.call
    book = test_server.Tests.book
    flow = test_server.Tests.flow
    upload = test_server.Tests.upload

    def account(self, username="localUser", kind="user"):
        return dict(username=username, password=secrets.token_urlsafe(24), kind=kind)

    def test_registration(self):
        d = self.account()
        dispatch("register", d)
        with self.assertRaises(Reject):
            dispatch("register", d | dict(username="LOCALUSER"))
        t = dispatch("login", d)
        self.assertEqual(t["path"], "/customer")
        with session() as c:
            r = get(c, "select * from credentials")
            self.assertNotEqual(r["digest"], d["password"].encode())
            self.assertEqual(len(r["salt"]), 16)
        for invalid in (
            dict(role="admin"),
            dict(secret="oldkey"),
            d | dict(kind="admin"),
            d | dict(password=secrets.token_hex(16)),
        ):
            with self.assertRaises(Reject):
                dispatch("login", invalid)

    def test_invite(self):
        code = self.call("admin", "enroll", name="机构", kind="lead", team="团队")[
            "code"
        ]
        d = self.account(kind="lead") | dict(secret=code)
        with self.assertRaises(Reject):
            dispatch("register", d | dict(kind="admin"))
        dispatch("register", d)
        with self.assertRaises(Reject):
            dispatch("register", d | dict(username="second"))
        t = dispatch("login", d)
        self.assertEqual(t["path"], "/agency")
        self.call("admin", "reset", account=t["role"])
        with self.assertRaises(Reject):
            dispatch("who", {}, t["token"])
        with self.assertRaises(Reject):
            dispatch("login", d)

    def test_expired(self):
        code = self.call(
            "lead",
            "invite",
            name="新人",
            kind="应急",
            skills="日常保洁",
            city="杭州",
            years=1,
        )["code"]
        with patch.object(access, "now", return_value=domain.now() + 90000):
            with self.assertRaises(Reject):
                dispatch("register", self.account(kind="worker") | dict(secret=code))

    def test_duplicate_invite(self):
        code = self.call("admin", "enroll", name="负责人", team="机构", kind="lead")[
            "code"
        ]
        gate = threading.Barrier(2)

        def enroll(i):
            gate.wait()
            try:
                dispatch(
                    "register",
                    self.account("boss" + str(i), "lead") | dict(secret=code),
                )
                return 1
            except Reject:
                return 0

        with ThreadPoolExecutor(2) as p:
            self.assertEqual(sum(p.map(enroll, [1, 2])), 1)

    def test_change_password(self):
        d = self.account()
        dispatch("register", d)
        a, b = [dispatch("login", d)["token"] for _ in range(2)]
        new = secrets.token_urlsafe(24)
        dispatch("password", dict(old=d["password"], password=new), a)
        for t in (a, b):
            with self.assertRaises(Reject):
                dispatch("view", {}, t)
        with self.assertRaises(Reject):
            dispatch("login", d)
        self.assertEqual(dispatch("login", d | dict(password=new))["kind"], "user")

    def test_cache(self):
        self.call("admin", "view")
        self.call("2", "view")

        def snap(role):
            return json.loads(dispatch("view", {}, self.tokens[role], http=True))

        self.assertFalse(snap("admin")["orders"])
        self.book()
        self.assertEqual(len(snap("admin")["orders"]), 1)
        self.assertFalse(snap("2")["orders"])
        self.call("admin", "active", account="2", on=0)
        with self.assertRaises(Reject):
            snap("2")

    def test_cache_deadline(self):
        self.book()
        t = self.tokens["user"]
        self.assertEqual(
            json.loads(dispatch("view", {}, t, http=True))["orders"][0]["state"],
            "待接单",
        )
        with patch.object(domain, "now", return_value=domain.now() + 121):
            self.assertEqual(
                json.loads(dispatch("view", {}, t, http=True))["orders"][0]["state"],
                "已超时",
            )

    def test_preferences(self):
        r = intelligence.understand(
            "明天下午两点到五点临时保洁，三公里内，四星以上，经验优先",
            date(2026, 12, 15),
        )
        self.assertEqual(
            (
                r["maxKm"],
                r["minStars"],
                r["minutes"],
                r["priority"],
                r["start"],
                r["missing"],
            ),
            (3, 4, 180, "经验优先", "14:00", []),
        )
        self.assertEqual(
            self.call("user", "match", **self.d, priority="经验优先")[0]["id"], 3
        )
        self.assertEqual(
            self.call("user", "match", **self.d, priority="距离优先")[0]["id"], 1
        )
        self.assertFalse(self.call("user", "match", **self.d, maxKm=1))

    def test_rating(self):
        self.flow(5)
        with self.assertRaises(Reject):
            self.call("1", "rate", id=1, stars=1)
        self.call("user", "rate", id=1, stars=3, comment="已评价")
        with self.assertRaises(Reject):
            self.call("user", "rate", id=1, stars=5)
        matched = self.call("user", "match", **self.d, priority="熟悉优先")
        self.assertEqual(
            (matched[0]["id"], matched[0]["visits"], matched[0]["rating"]), (1, 1, 3)
        )
        self.assertNotIn(
            1, [w["id"] for w in self.call("user", "match", **self.d, minStars=4)]
        )

    def test_private_scope(self):
        with self.assertRaises(Reject):
            dispatch("register", self.account(kind="admin"))
        with self.assertRaises(Reject):
            dispatch("register", self.account(kind="worker"))
        self.assertEqual(dispatch("init", {})["roles"], [])

    def test_scope_projection_in_cache(self):
        self.book(contact="synthetic", address="sample", lat=30, lng=120)
        for actor in ("1", "lead"):
            self.call(actor, "view")
            result = json.loads(dispatch("view", {}, self.tokens[actor], http=True))
            self.assertFalse(
                {"address", "contact", "lat", "lng"}.intersection(result["orders"][0])
            )
        self.call("1", "接单", id=1, rev=1)
        self.assertEqual(
            json.loads(dispatch("view", {}, self.tokens["1"], http=True))["orders"][0][
                "address"
            ],
            "sample",
        )

    def test_wrong_tab(self):
        self.call("user", "view")
        with self.assertRaises(Reject):
            dispatch("book", self.d, self.tokens["user"], http=True, expected="admin")
        self.assertFalse(self.call("user", "view")["orders"])

    def test_match_bounds(self):
        x = intelligence.understand(
            "预算不限，距离不限，改成半小时", date.today(), {"budget": 100, "maxKm": 3}
        )
        self.assertEqual((x["minutes"], x["budget"], x["maxKm"]), (30, 0, 0))
        with self.assertRaises(Reject):
            self.call("user", "match", **self.d, minStars=6)

    def test_http_security(self):
        from http.client import HTTPConnection
        import server

        class Quiet(server.Handler):
            def log_message(self, *args):
                pass

        s = server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)

        def request(op, params, headers=None):
            c = HTTPConnection("127.0.0.1", s.server_port, timeout=10)
            c.request(
                "POST",
                "/api/" + op,
                json.dumps(params),
                {"Content-Type": "application/json", "X-Helin-Web": "1"}
                | (headers or {}),
            )
            r = c.getresponse()
            result = (r.status, dict(r.getheaders()), json.loads(r.read()))
            c.close()
            return result

        d = self.account()
        self.assertEqual(
            request("register", d, {"Origin": "https://example.invalid"})[0], 403
        )
        self.assertEqual(request("register", d)[0], 200)
        status, h, b = request("login", d)
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", h["Set-Cookie"])
        self.assertIn("SameSite=Strict", h["Set-Cookie"])
        self.assertNotIn("token", b)
        self.assertIn("Content-Security-Policy", h)
        self.assertEqual(
            request("view", {}, {"Cookie": h["Set-Cookie"].split(";")[0]})[0], 200
        )
        for _ in range(2):
            s.throttle("test-bucket", 2, 60)
        with self.assertRaises(Reject) as ex:
            s.throttle("test-bucket", 2, 60)
        self.assertEqual(ex.exception.status, 429)
