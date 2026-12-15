from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pathlib import Path
import unittest, base64, threading
import domain, test_server, server, demo_access


class Pool(unittest.TestCase):
    setUp = test_server.Tests.setUp
    call = test_server.Tests.call
    book = test_server.Tests.book

    def test_concurrent_claim(self):
        first = self.call("user", "broadcast", **self.d)
        self.assertEqual(first, self.call("user", "broadcast", **self.d))
        gate = threading.Barrier(3)
        for actor in ["1", "2", "3"]:
            event = self.call(actor, "view")["calls"][0]
            self.assertNotIn("contact", event)
            self.assertNotIn("address", event)

        def claim(actor):
            gate.wait()
            try:
                return self.call(actor, "claim", **first)["oid"]
            except domain.Reject as e:
                return e.status

        with ThreadPoolExecutor(3) as pool:
            self.assertEqual(sorted(pool.map(claim, ["1", "2", "3"])), [1, 409, 409])
        view = self.call("user", "view")
        self.assertEqual(len(view["orders"]), 1)
        self.assertEqual(view["orders"][0]["state"], "待上门")
        self.assertEqual(view["calls"][0]["oid"], 1)

    def test_queue(self):
        self.call("admin", "fanout", width=1)
        i = self.call("user", "broadcast", **self.d)
        self.assertFalse(self.call("2", "view")["calls"])
        with self.assertRaises(domain.Reject):
            self.call("2", "claim", **i)
        self.call("1", "decline", **i)
        self.assertTrue(self.call("2", "view")["calls"])
        self.call("user", "withdraw", **i)
        with self.assertRaises(domain.Reject):
            self.call("2", "claim", **i)

    def test_deadline(self):
        i = self.call("user", "broadcast", **self.d)
        with patch.object(domain, "now", return_value=domain.now() + 180):
            with self.assertRaises(domain.Reject):
                self.call("1", "claim", **i)
        self.assertFalse(self.call("user", "view")["orders"])

    def test_recheck(self):
        i = self.call("user", "broadcast", **self.d)
        self.call("1", "switch", on=0)
        with self.assertRaises(domain.Reject):
            self.call("1", "claim", **i)
        self.call("2", "claim", **i)

    def test_picture(self):
        self.book()
        raw = Path("tests/sample.png").read_bytes()
        msg = self.call(
            "lead", "chatImage", id=1, base64=base64.b64encode(raw).decode()
        )
        self.assertEqual(self.call("user", "chatFile", **msg), (raw, "image/png"))
        with self.assertRaises(domain.Reject):
            self.call("3", "chatFile", **msg)
        self.assertTrue(self.call("admin", "since", id=1)["messages"][-1]["picture"])
        self.assertFalse(self.call("1", "view")["orders"][0]["media"])

    def test_wechat_login(self):
        with patch("gateway.wx_identity", return_value="unique"):
            with self.assertRaises(domain.Reject):
                server.dispatch("wxLogin", {"wxcode": "abc"})
            self.call("1", "wxBind", wxcode="abc")
            login = server.dispatch("wxLogin", {"wxcode": "def"})
            self.assertEqual(server.dispatch("who", {}, login["token"])["id"], "1")

    def test_subscription(self):
        import notices

        self.book()
        with domain.session() as c:
            c.execute(
                "update accounts set wx=? where id='user'", (domain.sha("wx-demo"),)
            )
        with (
            patch("gateway.wx_openid", return_value="wx-demo"),
            patch("notices.template", return_value="T"),
            patch("notices.send", return_value=True) as send,
        ):
            self.call("user", "subscribe", id=1, wxcode="code")
            self.call("1", "chat", id=1, body="chat")
            notices.pump()
            send.assert_not_called()
            self.call("1", "接单", id=1, rev=1)
            notices.pump()
            notices.pump()
            send.assert_called_once()
            self.assertEqual(send.call_args.args[0]["status"], "待上门")

    def test_private_import(self):
        import staff_import, io

        source = Path("docs/staff-example.csv").read_text(encoding="utf8")
        with domain.session() as c:
            c.execute("update profile set demo=0")
            c.commit()
            self.assertEqual(staff_import.ingest(c, io.StringIO(source))["created"], 2)
            with self.assertRaises(domain.Reject):
                staff_import.ingest(
                    c, io.StringIO(source.replace("长期", "invalid")), True
                )
            self.assertEqual(
                staff_import.ingest(c, io.StringIO(source), True)["created"], 2
            )
            self.assertEqual(
                staff_import.ingest(c, io.StringIO(source), True)["skipped"], 2
            )
            self.assertEqual(
                c.execute("select sum(verified) from workers where id>5").fetchone()[0],
                0,
            )

    def test_receipt(self):
        test_server.Tests.flow(self, 5)
        d = dict(id=1, ref="sample", amount=12900)
        with self.assertRaises(domain.Reject):
            self.call("user", "collect", **d)
        before = self.call("user", "version")
        for _ in range(2):
            self.call("admin", "collect", **d)
        self.assertNotEqual(before, self.call("user", "version"))
        self.assertEqual(
            self.call("user", "view")["orders"][0]["collection"]["amount"], 12900
        )
        self.assertNotIn("collection", self.call("lead", "view")["orders"][0])

    upload = test_server.Tests.upload

    def test_payment_boundaries(self):
        test_server.Tests.flow(self, 5)
        result = self.call("user", "paymentIntent", id=1, amount=1)
        self.assertEqual(result["amount"], 12900)
        self.assertFalse(result["enabled"])
        with self.assertRaises(domain.Reject):
            self.call("1", "paymentIntent", id=1)
        self.call("user", "申诉", id=1, body="测试", rev=6)
        self.call("admin", "受理", id=1, rev=7)
        r = self.call(
            "admin", "办结", id=1, body="测试", rev=8, refund=1000, channel="待回执"
        )
        with self.assertRaises(domain.Reject):
            self.call("user", "refundIntent", ref=r["ref"])
        intent = self.call("admin", "refundIntent", ref=r["ref"])
        self.assertEqual(
            (intent["amount"], intent["total"], intent["enabled"]), (1000, 12900, False)
        )
