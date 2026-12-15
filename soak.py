"""Timed HTTP soak, isolated synthetic data only."""

import tempfile, time, json, threading, statistics, http.client, math, sys
from concurrent.futures import ThreadPoolExecutor
import domain, market, server, demo_access
from collections import Counter


def run(seconds):
    assert domain.DEMO
    with tempfile.TemporaryDirectory() as tmp:
        domain.DB = tmp + "/soak.db"
        domain.setup()
        with domain.session() as c:
            market.expand(c)
        tokens = [
            demo_access.session_for(role) for role in ["user", "admin", "lead", "1"]
        ]

        class Quiet(server.Handler):
            def log_message(self, *a):
                pass

        h = server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
        threading.Thread(target=h.serve_forever, daemon=True).start()
        begin = time.monotonic()

        def runner(i):
            results = []
            j = i
            while time.monotonic() - begin < seconds:
                role = i % 4
                city = list(market.REGIONS)[j % 100]
                s = market.SERVICES[(j * 17) % 100]
                op = "view" if role else ("match" if j % 2 else "parse")
                payload = dict(
                    text=city + "明天下午临时" + s,
                    city=city,
                    area=market.REGIONS[city][0],
                    service=s,
                    mode="应急",
                    period="下午",
                    day=(domain.day() + domain.timedelta(days=2)).isoformat(),
                )
                start = time.monotonic()
                conn = http.client.HTTPConnection("127.0.0.1", h.server_port, timeout=8)
                try:
                    conn.request(
                        "POST",
                        "/api/" + op,
                        json.dumps(payload),
                        {
                            "Content-Type": "application/json",
                            "Authorization": "Bearer " + tokens[role],
                        },
                    )
                    r = conn.getresponse()
                    d = json.loads(r.read())
                    if r.status != 200:
                        status = str(r.status)
                    else:
                        valid = (
                            (
                                len(d) > 0
                                and all(
                                    x["city"] == city and s in x["skills"].split(",")
                                    for x in d
                                )
                            )
                            if op == "match"
                            else (d["service"] == s and d["city"] == city)
                            if op == "parse"
                            else (
                                d["me"]["id"] == ["user", "admin", "lead", "1"][role]
                                and len(d["staff"]) == [0, 2005, 1003, 1][role]
                            )
                        )
                        status = "ok" if valid else "wrong_data"
                except Exception as e:
                    status = type(e).__name__
                finally:
                    conn.close()
                results.append(
                    (op, status, round(1000 * (time.monotonic() - start), 2))
                )
                j += 1
                time.sleep(0.16 if role != 1 else 0.4)
            return results

        with ThreadPoolExecutor(8) as pool:
            rows = sum(pool.map(runner, range(8)), [])
        elapsed = time.monotonic() - begin
        h.shutdown()
        h.server_close()
        report = dict(
            seconds=round(elapsed, 2),
            threads=8,
            requests=len(rows),
            status=Counter(row[1] for row in rows),
        )
        for op in ["parse", "view", "match"]:
            times = sorted(t for k, _, t in rows if k == op)
            report[op] = {
                "n": len(times),
                "p95_ms": times[math.ceil(len(times) * 0.95) - 1],
                "p99_ms": times[math.ceil(len(times) * 0.99) - 1],
            }
        with domain.session() as c:
            report["integrity"] = c.execute("pragma integrity_check").fetchone()[0]
        print(json.dumps(report, indent=2))
        return report["status"]["ok"] == len(rows) and report["integrity"] == "ok"


if __name__ == "__main__":
    sys.exit(0 if run(int(sys.argv[1]) if len(sys.argv) > 1 else 120) else 1)
