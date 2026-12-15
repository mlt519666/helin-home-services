import unittest, tempfile, threading, base64, sqlite3
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import domain, server, demo_access, gateway
from server import dispatch, Reject
from pathlib import Path


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, domain, "DB", domain.DB)
        domain.DB = tmp.name + "/unit.db"
        server.setup()
        self.tokens = {}
        self.d = dict(
            service="日常保洁",
            day=self.call("user", "view")["tomorrow"],
            period="下午",
            mode="应急",
            city="杭州",
            area="西湖区",
            address="测试地址",
            contact="测试",
            worker=1,
            fee=12900,
            key="request-1",
        )

    def call(self, role, op, **d):
        if role not in self.tokens:
            self.tokens[role] = demo_access.session_for(role)
        return dispatch(op, d, self.tokens[role])

    def book(self, **kw):
        return self.call("user", "book", **(self.d | kw))

    def flow(self, n=4):
        self.book()
        for rev, op in enumerate(
            ["接单", "到达", "开工", "完工", "通过", "申诉", "受理", "办结"][:n], 1
        ):
            if rev == 4:
                self.upload()
            self.call(
                "1" if rev <= 4 else "user" if rev == 6 else "admin",
                op,
                id=1,
                rev=rev,
                body="完成",
                refund=2300,
            )

    def upload(self):
        return self.call(
            "1",
            "upload",
            id=1,
            rev=4,
            base64=base64.b64encode(Path("tests/sample.png").read_bytes()).decode(),
        )

    def test_race(self):
        self.call("admin", "enroll", kind="user", name="顾客二")
        ident = self.call("admin", "view")["accounts"][-1]["id"]
        self.tokens[ident] = demo_access.session_for(ident)
        gate = threading.Barrier(2)

        def contend(role):
            gate.wait()
            try:
                return self.call(role, "book", **self.d)["id"]
            except Reject as e:
                return e.status

        with ThreadPoolExecutor(2) as p:
            self.assertEqual(sorted(p.map(contend, ["user", ident])), [1, 409])

    def test_idempotent(self):
        self.assertEqual(self.book(), self.book())
        with self.assertRaises(Reject):
            self.book(address="新地址")

    def test_authorization(self):
        self.book()
        self.assertNotIn("address", self.call("1", "view")["orders"][0])
        self.assertEqual([], self.call("2", "view")["orders"])
        with self.assertRaises(Reject):
            self.call("2", "接单", id=1, rev=1)
        self.call("1", "接单", id=1, rev=1)
        self.assertIn("address", self.call("1", "view")["orders"][0])
        self.book(worker=3, key="request-2")
        self.assertEqual(len(self.call("lead", "view")["orders"]), 1)
        with self.assertRaises(Reject):
            self.call("lead", "active", worker=3, account="3", on=0)

    def test_session(self):
        self.call("1", "logout")
        with self.assertRaises(Reject):
            self.call("1", "view")
        with self.assertRaises(Reject):
            dispatch("view", {}, "fake")

    def test_demo_off(self):
        with patch.object(server, "DEMO", False):
            self.assertFalse(dispatch("init", {})["roles"])
            with self.assertRaises(Reject):
                dispatch("login", dict(role="admin"))

    def test_wx_stub(self):
        code = self.call(
            "lead",
            "invite",
            name="测试",
            kind="应急",
            skills="日常保洁",
            city="杭州",
            years=1,
        )["code"]
        with patch.object(gateway, "wx_identity", return_value="stub_openid"):
            d = dict(
                username="newstaff",
                kind="worker",
                password=domain.secrets.token_urlsafe(16),
            )
            dispatch("register", d | dict(secret=code))
            a = dispatch("login", d)
            self.assertEqual(a["kind"], "worker")
            dispatch("wxBind", {"wxcode": "test"}, a["token"])
            with domain.session() as c:
                self.assertEqual(
                    c.execute(
                        "SELECT wx FROM accounts WHERE id=?", (a["role"],)
                    ).fetchone()[0],
                    "stub_openid",
                )
        with self.assertRaises(Reject):
            dispatch("login", dict(secret=code))

    def test_periodic(self):
        args = dict(mode="长期", worker=4, step=7, count=4)
        self.assertEqual(len(self.book(**args)["ids"]), 4)
        with self.assertRaises(Reject):
            self.book(**args, key="request-2")
        self.assertEqual(len(self.call("user", "view")["orders"]), 4)

    def test_rest(self):
        self.call("lead", "rest", **self.d, on=1)
        with self.assertRaises(Reject):
            self.book()
        self.call("1", "rest", **self.d, on=0)
        self.book()
        with self.assertRaises(Reject):
            self.call("1", "rest", **self.d, on=1)

    def test_eligibility(self):
        for kw in [
            dict(years=30),
            dict(budget=5),
            dict(fee=1),
            dict(city="宁波"),
            dict(worker=4),
        ]:
            with self.assertRaises(Reject):
                self.book(**kw)
        self.call("admin", "settings", on=1, timeout=60, radius=5)
        with self.assertRaises(Reject):
            self.book(worker=4)
        self.call("4", "consent", on=1)
        self.book(worker=4)
        with self.assertRaises(Reject):
            self.book(worker=2, mode="长期", key="request-3")

    def test_cert(self):
        self.call("1", "cert", cert="资料", expires="2031-01-01")
        with self.assertRaises(Reject):
            self.book()
        with self.assertRaises(Reject):
            self.call("admin", "verify", worker=1, rev=1, on=1)
        self.call("admin", "verify", worker=1, rev=2, on=1)
        self.book()

    def test_inactive(self):
        self.call("1", "view")
        self.call("lead", "active", worker=1, account="1", on=0)
        with self.assertRaises(Reject):
            self.call("1", "view")
        with self.assertRaises(Reject):
            self.book()

    def test_price(self):
        self.call("admin", "price", name=self.d["service"], on=1, fee=20000)
        with self.assertRaises(Reject):
            self.book()
        self.book(fee=20000)
        self.call("admin", "city", name="杭州", on=0)
        with self.assertRaises(Reject):
            self.book(key="request-3", worker=2)

    def test_timeout(self):
        self.book()
        future = domain.now() + 121
        with patch.object(domain, "now", return_value=future):
            with self.assertRaises(Reject):
                self.call("1", "接单", id=1, rev=1)
            self.assertEqual(self.call("user", "view")["orders"][0]["state"], "已超时")
            self.book(key="request-3")

    def test_messages(self):
        self.book()
        self.call("lead", "chat", id=1, body="沟通")
        self.call("user", "read", id=1, last=2)
        self.assertEqual(self.call("user", "view")["orders"][0]["unread"], 0)
        with self.assertRaises(Reject):
            self.call("3", "chat", id=1, body="沟通")

    def test_cancel(self):
        self.flow(1)
        self.call("user", "申请取消", id=1, rev=2, body="取消")
        self.call("admin", "同意取消", id=1, rev=3)
        self.book(key="request-3")

    def test_media(self):
        self.flow(3)
        with self.assertRaises(Reject):
            self.call("1", "完工", id=1, rev=4, body="完成")
        with self.assertRaises(Reject):
            self.call("1", "upload", id=1, rev=4, base64="YWJj")
        self.upload()
        with self.assertRaises(Reject):
            self.call("3", "file", id=1)
        self.assertEqual(self.call("admin", "file", id=1)[1], "image/png")
        self.call("1", "deleteFile", id=1, file=1, rev=4)
        with self.assertRaises(Reject):
            self.call("1", "file", id=1)

    def test_return_review(self):
        self.flow()
        with self.assertRaises(Reject):
            self.book(key="request-4")
        self.call("admin", "退回", id=1, rev=5, body="请补充")
        with self.assertRaises(Reject):
            self.call("1", "完工", id=1, rev=6, body="完成")
        self.call(
            "1",
            "upload",
            id=1,
            rev=6,
            base64=base64.b64encode(Path("tests/sample.png").read_bytes()).decode(),
        )
        self.call("1", "完工", id=1, rev=6, body="完成")
        with self.assertRaises(Reject):
            self.call("admin", "通过", id=1, rev=5)
        self.call("admin", "通过", id=1, rev=7)
        with self.assertRaises(Reject):
            self.call("admin", "通过", id=1, rev=7)

    def test_rollback(self):
        self.flow()
        with domain.session() as c:
            c.execute(
                "CREATE TRIGGER fail BEFORE INSERT ON ledger BEGIN SELECT RAISE(ABORT,'fail'); END"
            )
        with self.assertRaises(sqlite3.Error):
            self.call("admin", "通过", id=1, rev=5)
        self.assertEqual(self.call("admin", "view")["orders"][0]["state"], "待审核")

    def test_refund(self):
        self.flow(7)
        self.assertEqual(self.call("lead", "view")["orders"][0]["frozen"], 12900)
        with self.assertRaises(Reject):
            self.call("admin", "办结", id=1, rev=8, refund=999999, body="退款")
        self.call("admin", "办结", id=1, rev=8, refund=3000, body="部分")
        with self.assertRaises(Reject):
            self.call("admin", "办结", id=1, rev=8, refund=3000, body="部分")
        server.setup()
        o = self.call("user", "view")["orders"][0]
        self.assertEqual((o["cents"], o["frozen"], len(o["ledger"])), (9900, 0, 2))

    def test_intent(self):
        x = self.call(
            "user",
            "parse",
            text="明天下午西湖区急需深度保洁，有猫，五年以上，预算300元",
        )
        self.assertEqual(
            (x["area"], x["years"], x["budget"], x["pet"], x["mode"], x["service"]),
            ("西湖区", 5, 300, True, "应急", "深度保洁"),
        )
        self.assertEqual(
            self.call("user", "parse", text="不要做饭，只收纳")["service"], "整理收纳"
        )

    def test_reassign(self):
        self.book()
        self.call("1", "拒单", id=1, rev=1)
        self.book(parent=1, worker=2, key="invite-2")
        with self.assertRaises(Reject):
            self.book(parent=1, worker=3, key="invite-3")
        self.call("2", "拒单", id=2, rev=1)
        self.book(parent=2, worker=3, key="invite-3")
        self.call("3", "拒单", id=3, rev=1)
        with self.assertRaises(Reject):
            self.book(parent=3, worker=1, key="invite-4")
        self.call("user", "support", id=3)
        self.call("admin", "resolve", id=3, body="已登记回访")
        self.assertEqual(self.call("user", "view")["orders"][0]["support"]["done"], 1)

    def test_payout(self):
        self.flow(5)
        with self.assertRaises(Reject):
            self.call("lead", "payout", id=1, cents=12900)
        self.call("admin", "payout", id=1, cents=12900)
        with self.assertRaises(Reject):
            self.call("admin", "payout", id=1, cents=12900)
        self.assertEqual(self.call("1", "view")["orders"][0]["paid"], 12900)

    def test_partial_batch_rollback(self):
        args = dict(mode="长期", worker=4, step=1, count=3)
        with domain.session() as c:
            c.execute(
                "CREATE TRIGGER reject_second BEFORE INSERT ON orders WHEN (SELECT count(*) FROM orders)=1 BEGIN SELECT RAISE(ABORT,'test'); END"
            )
        with self.assertRaises(sqlite3.Error):
            self.book(**args)
        self.assertFalse(self.call("admin", "view")["orders"])

    def test_permission_revoke(self):
        self.flow(1)
        with self.assertRaises(Reject):
            self.call("admin", "active", account="1", on=0)
        with self.assertRaises(Reject):
            self.call("user", "settings", timeout=80, on=1, radius=30)
        with self.assertRaises(Reject):
            self.call("1", "price", name="日常保洁", on=0, fee=50)

    def test_contracts(self):
        import evaluate

        self.assertEqual(100, len(evaluate.cases))
        for _, q, expected in evaluate.cases:
            result = evaluate.extract(q, evaluate.TODAY)
            self.assertEqual({k: result[k] for k in expected}, expected, q)

    def test_backup(self):
        from backup import backup

        self.flow(5)
        target = domain.DB + ".copy"
        backup(Path(domain.DB).resolve(), target)
        with self.assertRaises(FileExistsError):
            backup(Path(domain.DB).resolve(), target)
        domain.DB = target
        server.setup()
        with self.assertRaises(Reject):
            self.call("user", "view")
        self.tokens.clear()
        self.assertEqual(self.call("user", "view")["orders"][0]["cents"], 12900)

    def test_private_db(self):
        with (
            patch.object(domain, "DEMO", False),
            patch.object(server, "DEMO", False),
            patch.dict(domain.os.environ, HELIN_ADMIN=domain.secrets.token_urlsafe(32)),
        ):
            with self.assertRaises(Reject):
                server.setup()
            domain.DB += ".private"
            server.setup()
            d = dict(
                username="admin",
                kind="admin",
                password=domain.secrets.token_urlsafe(16),
            )
            dispatch("register", d | dict(secret=domain.os.environ["HELIN_ADMIN"]))
            admin = dispatch("login", d)["token"]
            self.assertFalse(dispatch("view", {}, admin)["staff"])
            self.assertEqual(len(dispatch("view", {}, admin)["accounts"]), 1)
            code = dispatch(
                "enroll", dict(kind="lead", team="测试机构", name="负责人"), admin
            )["code"]
            d = dict(
                username="leader",
                kind="lead",
                password=domain.secrets.token_urlsafe(16),
            )
            dispatch("register", d | dict(secret=code))
            self.assertEqual(dispatch("login", d)["kind"], "lead")
