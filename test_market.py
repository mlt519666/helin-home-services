import unittest
import market, domain, test_server, access
from domain import Reject


class Market(unittest.TestCase):
    call = test_server.Tests.call

    def setUp(self):
        test_server.Tests.setUp(self)
        with domain.session() as c:
            market.expand(c)

    def test_seed_once_and_private_guard(self):
        with domain.session() as c:
            c.execute("UPDATE services SET fee=777 WHERE name='空调清洗'")
            market.expand(c)
            self.assertEqual(
                c.execute("select count(*) from workers").fetchone()[0], 2005
            )
            self.assertEqual(
                c.execute("select fee from services where name='空调清洗'").fetchone()[
                    0
                ],
                777,
            )
            c.execute("update profile set demo=0")
            with self.assertRaises(ValueError):
                market.expand(c)

    def test_every_city_service_and_mode(self):
        with domain.session() as c:
            for city, areas in market.REGIONS.items():
                workers = c.execute(
                    "SELECT kind,skills FROM workers WHERE verified AND online AND city=?",
                    (city,),
                ).fetchall()
                for kind in ["应急", "长期"]:
                    self.assertEqual(
                        {
                            s
                            for k, skills in workers
                            if k == kind
                            for s in skills.split(",")
                        },
                        set(market.SERVICES + market.BASE),
                    )
            self.assertGreaterEqual(sum(map(len, market.REGIONS.values())), 300)

    def test_catalog_end_to_end(self):
        with domain.session() as c:
            for city, areas in market.REGIONS.items():
                for s in market.SERVICES + market.BASE:
                    for mode in ("长期", "应急"):
                        rows = domain.matches(
                            c,
                            self.d
                            | dict(city=city, area=areas[0], service=s, mode=mode),
                            "user",
                        )
                        self.assertTrue(rows, (city, s, mode))
                        self.assertTrue(
                            all(
                                w["city"] == city
                                and w["kind"] == mode
                                and s in w["skills"].split(",")
                                and w["fee"] > 0
                                for w in rows
                            )
                        )

    def test_new_order_fulfillment(self):
        r = self.call(
            "user", "parse", text="上海徐汇区明天下午三点临时洗空调，预算三百元"
        )
        self.assertEqual(r["service"], "空调清洗")
        args = {**self.d, **r, "pet": int(r["pet"])}
        w = self.call("user", "match", **args)[0]
        self.assertEqual(w["fee"], 16900)
        self.assertEqual(w["city"], "上海")
        args.update(worker=w["id"], fee=w["fee"])
        oid = self.call("user", "book", **args)["id"]
        self.assertEqual(self.call("user", "match", **args), [])
        self.call(str(w["id"]), "接单", id=oid, rev=1)
        self.assertEqual(self.call("user", "view")["orders"][0]["state"], "待上门")
        self.assertFalse(self.call("1", "view")["orders"])

    def test_conflicts_and_negation(self):
        for text, key in [
            ("上海徐汇区和静安区洗地毯", "唯一区域"),
            ("北京或上海明天洗冰箱", "唯一城市"),
            ("不要洗空调", "服务"),
            ("上海海淀区临时做饭", "唯一区域"),
        ]:
            self.assertIn(key, self.call("user", "parse", text=text)["missing"])

    def test_large_scope_cache(self):
        import gateway, demo_access, json

        a = demo_access.session_for("admin")
        b = demo_access.session_for("lead")
        payload = gateway.handle("view", {}, a, http=True)
        self.assertIn(payload, gateway.snapshots.values())
        self.assertEqual(len(json.loads(payload)["staff"]), 2005)
        rows = json.loads(gateway.handle("view", {}, b, http=True))["staff"]
        self.assertEqual(len(rows), 1003)
        self.assertTrue(all(w["team"] == "青禾" for w in rows))
        self.call("admin", "price", name="冰箱清洗", fee=11100, on=1)
        self.assertEqual(
            json.loads(gateway.handle("view", {}, a, http=True))["fees"]["冰箱清洗"],
            11100,
        )
        self.assertLessEqual(sum(map(len, gateway.snapshots.values())), 32 * 1024**2)

    def test_budget_and_stop(self):
        args = self.d | dict(city="成都", area="武侯区", service="窗帘清洗", budget=30)
        self.assertEqual(self.call("user", "match", **args), [])
        args.update(budget=500)
        self.assertTrue(self.call("user", "match", **args))
        self.call("admin", "price", name=args["service"], fee=14900, on=0)
        with self.assertRaises(Reject):
            self.call("user", "match", **args)

    def test_short_queries(self):
        for text, expected in [
            ("冷气", "空调清洗"),
            ("做菜", "上门做饭"),
            ("纱窗", "纱窗清洗"),
            ("空调清冼", "空调清洗"),
            ("沙发或者地毯", ""),
            ("维修空调", ""),
            ("不需要沙发，只要冰柜", "冰箱清洗"),
        ]:
            r = self.call("user", "parse", text=text)
            self.assertEqual(r["service"], expected, text)
        self.call("admin", "price", name="空调清洗", fee=10000, on=0)
        r = self.call("user", "parse", text="空调清洗")
        self.assertNotIn("空调清洗", r["suggestions"])
        self.assertFalse(r["service"])

    def test_password_bounds(self):
        for p in ["12345", " " * 6, "长" * 129]:
            with self.assertRaises(Reject):
                access.auth_input(dict(username="abc", kind="user", password=p))
        for p in ["123456", "中文密码六位", "长" * 128]:
            self.assertEqual(
                access.auth_input(dict(username="abc", kind="user", password=p))[1], p
            )
