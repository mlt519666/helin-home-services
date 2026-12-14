"""仅供隔离测试，拒绝写入已有数据库。"""

from pathlib import Path
from server import *
import base64


def seed():
    assert os.getenv("DEMO_DB") and not Path(DB).exists()
    setup()
    tokens = {}

    def call(w, op, **d):
        w = str(w)
        if w not in tokens:
            tokens[w] = dispatch("login", dict(role=w))["token"]
        return dispatch(op, d, tokens[w])

    image = base64.b64encode((ROOT / "tests/sample.png").read_bytes()).decode()
    for j, (worker, s, steps) in enumerate(
        [
            (3, "上门做饭", 5),
            (4, "整理收纳", 5),
            (2, "整理收纳", 4),
            (1, "深度保洁", 6),
            (5, "上门做饭", 2),
            (3, "日常保洁", 1),
            (4, "日常保洁", 0),
            (2, "日常保洁", 4),
            (1, "日常保洁", 5),
            (5, "上门做饭", 3),
        ]
    ):
        d = dict(
            city="杭州",
            area="西湖区",
            mode="长期" if worker > 3 else "应急",
            day=(day() + timedelta(days=2 + j // 3)).isoformat(),
            period=PERIODS[j % 3],
            service=s,
        )
        fee = call("user", "match", **d)[0]["fee"]
        i = call(
            "user",
            "book",
            **d,
            worker=worker,
            fee=fee,
            address="样例路 1 号",
            contact="示例顾客",
            key=f"fixture-{j}",
        )["id"]
        for rev, op in enumerate(
            ["接单", "到达", "开工", "完工", "通过", "申诉"][:steps], 1
        ):
            if op == "完工":
                call(worker, "upload", id=i, rev=rev, base64=image)
            call(
                "admin" if op == "通过" else "user" if op == "申诉" else worker,
                op,
                id=i,
                rev=rev,
                body={"申诉": "请复核服务范围", "完工": "服务已完成，请审核附件"}.get(
                    op, ""
                ),
            )
    call("5", "cert", cert="家政技能证 · 样例 005", expires="2030-08-31")


if __name__ == "__main__":
    seed()
