from datetime import date, timedelta
import unittest, base64, sqlite3, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import test_server, domain, accounting, intelligence, evaluate
from domain import Reject


class Extended(unittest.TestCase):
    setUp = test_server.Tests.setUp
    call = test_server.Tests.call
    book = test_server.Tests.book
    flow = test_server.Tests.flow
    upload = test_server.Tests.upload

    def order(self, role="admin"):
        return self.call(role, "view")["orders"][0]

    def plan(self, **kw):
        d = dict(
            worker=4,
            first=self.d["day"],
            last=self.d["day"],
            week="1234567",
            starts="09:00",
            ends="17:00",
            salary=600000,
            trial=1,
            trialRate=80,
            overtime=4800,
        )
        self.call("lead", "plan", **(d | kw))
        return self.call("4", "view")["staff"][0]["shifts"][0]

    def test_models(self):
        for _, q, expected in evaluate.cases:
            r = intelligence.understand(q, evaluate.TODAY)
            self.assertEqual({k: r[k] for k in expected}, expected, q)

    def test_clarify(self):
        r = intelligence.understand(
            "下周二下午三点半临时准备一家人的饭菜，预算两百元", date(2026, 12, 15)
        )
        self.assertEqual(
            (r["day"], r["start"], r["service"], r["budget"]),
            ("2026-12-22", "15:30", "上门做饭", 200),
        )
        x = intelligence.understand("改成后天上午十点，有猫", date(2026, 12, 15), r)
        self.assertEqual(
            (x["day"], x["start"], x["budget"], x["mode"], x["pet"]),
            ("2026-12-17", "10:00", 200, "应急", True),
        )
        self.assertFalse(
            intelligence.understand("明天或后天做饭和保洁", date(2026, 12, 15))[
                "service"
            ]
        )

    def test_territory(self):
        self.call("lead", "zone", worker=1, areas="西湖区", lat=30, lng=120)
        with self.assertRaises(Reject):
            self.book(area="滨江区")
        with self.assertRaises(Reject):
            self.book(lat=31, lng=121)
        self.book(lat=30.001, lng=120)

    def test_quote(self):
        self.call(
            "admin",
            "catalog",
            service="日常保洁",
            urgent=2500,
            discount=1000,
            details="扫地",
            excluded="擦窗",
        )
        with self.assertRaises(Reject):
            self.book()
        self.book(fee=14400)
        self.assertEqual(self.order()["arrangement"]["extra"], 2500)

    def test_overlap_boundary(self):
        self.book(start="13:00", minutes=90)
        with self.assertRaises(Reject):
            self.book(start="14:29", key="overlap01")
        self.book(start="14:30", key="boundary1")

    def test_night(self):
        self.plan(starts="21:00", ends="06:00")
        self.book(worker=4, mode="长期", start="23:00", period="晚上", minutes=180)
        tomorrow = (date.fromisoformat(self.d["day"]) + timedelta(days=1)).isoformat()
        for start in ("01:59", "05:00"):
            with self.assertRaises(Reject):
                self.book(
                    worker=4,
                    day=tomorrow,
                    period="上午",
                    mode="长期",
                    start=start,
                    key="overnight",
                )
        self.book(
            worker=4,
            day=tomorrow,
            period="上午",
            mode="长期",
            start="02:00",
            key="overnight",
        )

    def test_calendar(self):
        end = (date.fromisoformat(self.d["day"]) + timedelta(days=13)).isoformat()
        with self.assertRaises(Reject):
            self.book(worker=4, mode="长期", until=end, week="15", monthly=80)
        self.assertEqual(
            len(
                self.book(worker=4, mode="长期", until=end, week="15", monthly=600)[
                    "ids"
                ]
            ),
            4,
        )

    def test_payroll(self):
        x = self.plan()
        m = self.d["day"][:7]
        self.call("lead", "wages", worker=4, month=m, state="草稿")
        with self.assertRaises(Reject):
            self.call("admin", "wages", worker=4, month=m, state="已确认", rev=1)
        self.call(
            "lead", "attendance", id=x["id"], status="出勤", rev=1, actual=480, extra=90
        )
        self.assertFalse(self.call("4", "view")["staff"][0]["payroll"])
        p = self.call("lead", "wages", worker=4, month=m, state="草稿")
        self.assertEqual(p["allowance"], 7200)
        self.assertEqual(p["base"], round(600000 * 0.8 * 480 / p["standard"]))
        with self.assertRaises(Reject):
            self.call("lead", "wages", worker=4, month=m, state="已确认", rev=1)
        self.call("admin", "wages", worker=4, month=m, state="已确认", rev=1)
        with self.assertRaises(Reject):
            self.call("lead", "attendance", id=x["id"], status="请假", rev=2)
        self.call("admin", "wages", worker=4, month=m, state="已发放", rev=2)
        with self.assertRaises(Reject):
            self.call("admin", "wages", worker=4, month=m, state="已发放", rev=2)

    def test_leave(self):
        x = self.plan()
        self.call("lead", "attendance", id=x["id"], status="请假", rev=1)
        with self.assertRaises(Reject):
            self.book(worker=4, mode="长期")
        with self.assertRaises(Reject):
            self.call("lead", "preview", worker=5, month=self.d["day"][:7])

    def test_split(self):
        self.call("admin", "policy", team="青禾", agency=1200, platform=500)
        self.book()
        self.call("admin", "policy", team="青禾", agency=2200, platform=1000)
        self.flow(5)
        b = self.order()["split"]
        self.assertEqual((b["worker"], b["agency"], b["platform"]), (10707, 1548, 645))
        self.assertNotIn("split", self.order("user"))

    def test_rounding(self):
        prev = [0] * 3
        for n in range(1, 10010):
            x = list(accounting.split(n, dict(agency=2357, platform=769)).values())
            self.assertEqual(sum(x), n)
            self.assertTrue(all(a >= b for a, b in zip(x, prev)))
            prev = x

    def test_refund_race(self):
        self.flow(7)
        r = self.call(
            "admin", "办结", id=1, rev=8, body="同意", refund=3500, channel="模拟失败"
        )
        self.assertEqual(self.order()["state"], "退款中")
        args = dict(ref=r["ref"], amount=3500, ok=1)
        with self.assertRaises(Reject):
            self.call("user", "callback", **args)
        with self.assertRaises(Reject):
            self.call("admin", "callback", **(args | dict(amount=123)))
        gate = threading.Barrier(4)

        def submit(_):
            gate.wait()
            return self.call("admin", "callback", **args)

        with ThreadPoolExecutor(4) as pool:
            list(pool.map(submit, range(4)))
        self.assertEqual(self.order()["split"]["net"], 9400)
        self.assertEqual(len(self.call("user", "view")["credits"]), 1)
        self.assertEqual(self.order()["returns"][0]["attempts"], 2)

    def test_chargeback(self):
        self.call("admin", "policy", team="青禾", agency=1000, platform=500)
        self.flow(5)
        self.call("admin", "settle", party="agency", amount=1290, id=1, rev=0)
        self.call("user", "申诉", body="退", id=1, rev=6)
        with self.assertRaises(Reject):
            self.call("admin", "settle", party="platform", amount=645, id=1, rev=0)
        self.call("admin", "受理", id=1, rev=7)
        self.call("admin", "办结", id=1, rev=8, body="同意", decision="全额退款")
        self.assertEqual(self.order()["split"]["agencyDue"], -1290)
        self.call("admin", "settle", party="agency", amount=-1290, id=1, rev=1)
        self.assertEqual(self.order()["split"]["agencyDue"], 0)

    def test_repeat_case(self):
        self.flow(8)
        self.call("user", "复议", id=1, rev=self.order()["rev"], body="补充")
        self.call("admin", "受理", id=1, rev=self.order()["rev"])
        self.call(
            "admin",
            "办结",
            id=1,
            rev=self.order()["rev"],
            decision="全额退款",
            body="同意",
        )
        self.assertEqual(
            sum(r["cents"] for r in self.call("user", "view")["credits"]), 12900
        )
        self.assertEqual(len(self.order()["cases"]), 2)

    def test_rework(self):
        self.flow(7)
        self.call(
            "admin",
            "办结",
            id=1,
            rev=8,
            day=self.d["day"],
            period="晚上",
            decision="返工",
            body="安排",
        )
        self.assertEqual(self.order()["fee"], 0)
        self.assertEqual(self.order()["rework"][0]["parent"], 1)

    def test_rollback_credit(self):
        self.flow(7)
        with domain.session() as c:
            c.execute(
                "CREATE TRIGGER fail_ref BEFORE INSERT ON reversals BEGIN SELECT RAISE(ABORT,'fail'); END"
            )
        with self.assertRaises(sqlite3.Error):
            self.call("admin", "办结", id=1, rev=8, body="同意", refund=1200)
        self.assertFalse(self.call("user", "view")["credits"])
        self.assertEqual(self.order()["state"], "处理中")

    def test_draft(self):
        self.book()
        self.call("1", "draft", id=1, rev=1, body="草稿")
        self.assertFalse(self.order()["draft"])
        for _ in range(2):
            self.call("1", "chat", id=1, key="one", body="提交")
        o = self.order("1")
        self.assertFalse(o["draft"])
        self.assertEqual(len(o["msgs"]), 2)

    def test_cert(self):
        self.call(
            "1",
            "cert",
            cert="证明",
            expires="2030-12-01",
            base64=base64.b64encode(Path("tests/sample.png").read_bytes()).decode(),
        )
        with self.assertRaises(Reject):
            self.call("admin", "verify", worker=1, rev=2, on=1)
        self.call("lead", "precheck", worker=1, rev=2)
        self.call("admin", "verify", worker=1, rev=2, on=1)
        self.book()

    def test_transfer(self):
        self.flow(5)
        self.call("admin", "transfer", worker=1, team="春和")
        self.assertEqual(self.order("lead")["team"], "青禾")
        self.assertNotIn(1, [r["id"] for r in self.call("lead", "view")["staff"]])

    def test_chunk(self):
        self.flow(3)
        raw = Path("tests/sample.png").read_bytes()

        def part(i, chunk):
            return self.call(
                "1",
                "chunk",
                id=1,
                rev=4,
                key="sample",
                index=i,
                total=2,
                base64=base64.b64encode(chunk).decode(),
            )

        self.assertFalse(part(1, raw[500:])["complete"])
        self.assertFalse(part(1, raw[500:])["complete"])
        with self.assertRaises(Reject):
            part(1, b"different")
        with self.assertRaises(Reject):
            part(0, b"bad")
        self.assertTrue(part(0, raw[:500])["complete"])
        self.assertEqual(part(1, raw[500:])["id"], 1)
        self.assertEqual(self.call("admin", "file", id=1)[0], raw)
        self.assertEqual(len(self.order()["media"]), 1)

    def test_night_rest(self):
        self.book(period="晚上", start="23:30", minutes=180)
        dt = (date.fromisoformat(self.d["day"]) + timedelta(days=1)).isoformat()
        with self.assertRaises(Reject):
            self.call("1", "rest", day=dt, worker=1, period="上午", on=1)

    def test_alternatives(self):
        self.book(worker=4, mode="长期")
        alts = self.call(
            "user", "alternatives", **(self.d | dict(mode="长期", years=9))
        )
        self.assertTrue(alts)
        self.assertFalse(
            self.call("user", "alternatives", **(self.d | dict(mode="长期", years=30)))
        )

    def test_untrusted_quote(self):
        with self.assertRaises(Reject):
            self.book(quote=[["bad", "bad"]])

    def test_reject_wrong_format(self):
        self.flow(3)
        raw = Path("tests/sample.png").read_bytes()
        with self.assertRaises(Reject):
            self.call(
                "1", "upload", id=1, rev=4, base64=base64.b64encode(raw[:-1]).decode()
            )

    def test_incremental(self):
        self.book()
        self.call("1", "chat", id=1, body="收到", key="hello")
        tail = self.call("user", "since", id=1, after=1)
        self.assertEqual([m["body"] for m in tail["messages"]], ["收到"])
        with self.assertRaises(Reject):
            self.call("2", "since", id=1, after=0)

    def test_contract_renewal(self):
        x = self.plan()
        m = self.d["day"][:7]
        self.call("lead", "attendance", id=x["id"], status="出勤", rev=1)
        args = dict(worker=4, month=m)
        preview = self.call("lead", "wages", **args, state="草稿")
        self.call("admin", "wages", **args, state="已确认", rev=1)
        start = (date.fromisoformat(self.d["day"]) + timedelta(days=45)).isoformat()
        renewal = dict(
            worker=4,
            first=start,
            last=start,
            week="1234567",
            starts="08:00",
            ends="17:00",
            salary=850000,
            rev=1,
        )
        with self.assertRaises(Reject):
            self.call("admin", "plan", **renewal)
        self.call("admin", "wages", **args, state="已发放", rev=2)
        self.call("admin", "plan", **renewal)
        self.assertEqual(preview, self.call("4", "preview", **args))
        self.assertEqual(
            self.call("4", "view")["staff"][0]["contract"]["salary"], 850000
        )
