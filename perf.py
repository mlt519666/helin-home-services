"""Run on a new synthetic loopback database only. Requires Python 3.12."""

import concurrent.futures as cf, os, tempfile, sys, secrets, sqlite3, hashlib, json, time, http.client, threading, math, subprocess
from pathlib import Path


def probe():
    import domain
    from fixture import seed
    from server import Handler, ThreadingHTTPServer

    assert domain.DEMO and not Path(domain.DB).exists()
    seed()
    if "--market" in sys.argv:
        import market

        with domain.session() as db:
            market.expand(db)
    with domain.session() as c:
        for i in range(110):
            key = c.execute(
                "insert into orders(client,worker,service,city,area,slot,state,fee,mode,created,deadline,contact,address,note) values('user',1,'日常保洁','杭州','西湖区','2025-01-01上午','已取消',12900,'应急',?,0,'','','')",
                (domain.now(),),
            ).lastrowid
            c.execute(
                "insert into terms values(?,'青禾',1200,500,'2025-01-01T09:00','2025-01-01T11:00',12900,0,0)",
                (key,),
            )
            domain.message(c, key, "user", "测试消息")

        def issue(actor):
            t = secrets.token_urlsafe(24)
            c.execute(
                "insert into sessions values(?,?,?)",
                (domain.sha(t), actor, domain.now() + 3600),
            )
            return t

        admin = issue("admin")
        tokens = []
        for j in range(50):
            actor = "probe" + str(j)
            c.execute(
                "insert into accounts(id,name,kind,team) values(?,?,'user','')",
                (actor, actor),
            )
            tokens.append(issue(actor))

    class Quiet(Handler):
        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    sizes = []

    def request(op, token, args):
        start = time.perf_counter()
        try:
            conn = http.client.HTTPConnection(
                "127.0.0.1", httpd.server_port, timeout=30
            )
            conn.request(
                "POST",
                "/api/" + op,
                json.dumps(args),
                {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + token,
                },
            )
            r = conn.getresponse()
            payload = r.read()
            data = json.loads(payload)
            conn.close()
            if op == "view" and r.status == 200:
                assert len(data["orders"]) == 120
            if r.status == 200:
                sizes.append(len(payload))
            return r.status, round((time.perf_counter() - start) * 1000, 2)
        except Exception:
            return 0, round((time.perf_counter() - start) * 1000, 2)

    report = {}
    if "--market" in sys.argv:
        import gateway

        with domain.session() as c:
            report["adminBytes"] = len(
                json.dumps(
                    gateway.handle("view", {}, admin),
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode()
            )
    for op, n, parallel in [("view", 60, 10), ("book", 50, 50)]:
        sizes.clear()
        gate = threading.Barrier(parallel)

        def one(i):
            if i < parallel:
                gate.wait(timeout=30)
            if op == "view":
                return request(op, admin, {})
            return request(
                op,
                tokens[i],
                dict(
                    key="booking-1",
                    worker=1,
                    service="日常保洁",
                    fee=12900,
                    city="杭州",
                    area="西湖区",
                    mode="应急",
                    day=(domain.day() + domain.timedelta(days=10)).isoformat(),
                    period="上午",
                    contact="demo",
                    address="demo",
                ),
            )

        with cf.ThreadPoolExecutor(parallel) as pool:
            t = time.perf_counter()
            pairs = list(pool.map(one, range(n)))
            elapsed = time.perf_counter() - t
        statuses = [x for x, _ in pairs]
        lat = sorted(t for _, t in pairs)
        report[op] = dict(
            count=n,
            successBodyBytes=sum(sizes),
            successMiBps=round(sum(sizes) / elapsed / 1048576, 3),
            parallel=parallel,
            status={k: statuses.count(k) for k in set(statuses)},
            rps=round(n / elapsed, 2),
            ms={q: lat[math.ceil(n * q / 100) - 1] for q in [50, 95, 99]},
            samples=lat,
        )
    with domain.session() as c:
        report["accepted"] = c.execute(
            "select count(*) from orders where client like 'probe%'"
        ).fetchone()[0]
    httpd.shutdown()
    httpd.server_close()
    print(json.dumps(report))


if __name__ == "__main__":
    if "--child" in sys.argv:
        probe()
    else:
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, DEMO_DB=str(Path(tmp) / "bench.db"), HELIN_DEMO="1")
            subprocess.run(
                [sys.executable, __file__, "--child", *sys.argv[1:]],
                env=env,
                check=True,
            )
