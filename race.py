"""离散档期竞争正确性。线程级回归，不能推断生产吞吐量。"""

import tempfile, threading
from concurrent.futures import ThreadPoolExecutor
import domain, server


def trial(n):
    with tempfile.TemporaryDirectory() as tmp:
        domain.DB = tmp + "/race.db"
        server.setup()
        with domain.session() as c:
            c.executemany(
                "INSERT INTO accounts(id,name,kind,team) VALUES(?,?,'user','')",
                [(f"u{i}", str(i)) for i in range(n)],
            )
        tokens = [
            server.dispatch("login", dict(role=f"u{i}"))["token"] for i in range(n)
        ]
        gate = threading.Barrier(n)

        def one(token):
            gate.wait(timeout=30)
            try:
                server.dispatch(
                    "book",
                    dict(
                        service="日常保洁",
                        day=(domain.day() + domain.timedelta(days=1)).isoformat(),
                        period="下午",
                        mode="应急",
                        city="杭州",
                        area="西湖区",
                        address="模拟",
                        contact="test",
                        worker=1,
                        fee=12900,
                        key="unique-id",
                    ),
                    token,
                )
                return 200
            except domain.Reject as e:
                return e.status

        with ThreadPoolExecutor(n) as pool:
            codes = list(pool.map(one, tokens))
        with domain.session() as c:
            rows = c.execute("SELECT count(*) FROM orders").fetchone()[0]
        assert rows == codes.count(200) == 1 and codes.count(409) == n - 1
        print(f"{n} clients: {rows} order, {codes.count(409)} conflicts")


if __name__ == "__main__":
    for n in [2, 10, 50]:
        trial(n)
