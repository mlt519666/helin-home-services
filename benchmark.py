"""Benchmark offline intent extraction or grade externally generated JSONL predictions. No outbound network."""

from datetime import date
import argparse, json, collections, sys
from pathlib import Path
from intelligence import understand
from market import SERVICES, REGIONS, ALIASES, resolve

TODAY = date(2026, 12, 15)


def corpus():
    for n, city in enumerate(REGIONS):
        for j in range(5):
            s = SERVICES[(n + 21 * j) % 100]
            area = REGIONS[city][j % 3]
            base = dict(city=city, area=area, service=s)
            if j == 0:
                yield (
                    "指定",
                    f"{city}{area}明天下午临时{s}，至少三年经验，预算三百元",
                    None,
                    base
                    | dict(
                        years=3,
                        budget=300,
                        day="2026-12-16",
                        mode="应急",
                        period="下午",
                    ),
                )
            if j == 1:
                yield (
                    "多条件",
                    f"{city}{area}后天上午长期{s}，有猫，五公里内，口碑优先",
                    None,
                    base
                    | dict(
                        day="2026-12-17",
                        mode="长期",
                        pet=True,
                        maxKm=5,
                        priority="口碑优先",
                    ),
                )
            if j == 2:
                yield (
                    "改口",
                    f"{city}{area}不要{SERVICES[(n + 1) % 100]}，只要{s}，明天下午三点到五点，临时",
                    None,
                    base | dict(start="15:00", minutes=120),
                )
            if j == 3:
                yield (
                    "补充",
                    "改到后天上午十点，预算不限",
                    base
                    | dict(day="2026-12-16", period="下午", budget=200, mode="长期"),
                    base | dict(day="2026-12-17", start="10:00", mode="长期", budget=0),
                )
            if j == 4:
                yield (
                    "歧义",
                    f"{city}{area}明天上午临时{s}或者{SERVICES[(n + 4) % 100]}",
                    None,
                    base | dict(service=""),
                )
    for alias, service in ALIASES.items():
        yield (
            "口语",
            "上海徐汇区明天下午临时" + alias,
            None,
            dict(city="上海", area="徐汇区", service=service),
        )


def run():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--export", type=Path)
    group.add_argument("--predictions", type=Path)
    args = parser.parse_args()
    cases = list(corpus())
    if args.export:
        with args.export.open("x", encoding="utf8") as f:
            for i, (_, q, p, _) in enumerate(cases):
                print(
                    json.dumps(
                        dict(id=i, text=q, context=p, today=str(TODAY)),
                        ensure_ascii=False,
                    ),
                    file=f,
                )
        return True
    results = {}
    if args.predictions:
        for line in args.predictions.read_text(encoding="utf-8-sig").splitlines():
            v = json.loads(line)
            if (
                type(v["id"]) is not int
                or v["id"] in results
                or not isinstance(v["result"], dict)
            ):
                raise ValueError("重复编号或格式错误")
            results[v["id"]] = v["result"]
        if set(results) != set(range(len(cases))):
            raise ValueError("缺失或多余预测")
    scores = collections.defaultdict(lambda: [0, 0])
    errors = []
    for i, (tag, q, p, expected) in enumerate(cases):
        r = results[i] if args.predictions else resolve(understand(q, TODAY, p), q, p)
        bad = [
            k
            for k, v in expected.items()
            if r.get(k) != v or isinstance(v, bool) != isinstance(r.get(k), bool)
        ]
        scores[tag][1] += 1
        if bad:
            errors.append([i, bad])
        else:
            scores[tag][0] += 1
    print(
        json.dumps(
            dict(
                source="external" if args.predictions else "offline",
                passed=len(cases) - len(errors),
                total=len(cases),
                groups=scores,
                errors=errors,
            ),
            ensure_ascii=False,
        )
    )
    return not errors


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
