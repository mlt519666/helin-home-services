"""仅供隔离测试，拒绝写入已有数据库。"""

from pathlib import Path
from server import *
import demo_access
import base64


def seed():
    assert os.getenv("DEMO_DB") and not Path(DB).exists()
    setup()
    tokens = {}

    def call(w, op, **d):
        w = str(w)
        if w not in tokens:
            tokens[w] = demo_access.session_for(w)
        return dispatch(op, d, tokens[w])

    call("admin", "policy", team="青禾", agency=1200, platform=500)
    call("admin", "policy", team="春和", agency=900, platform=400)
    call(
        "admin",
        "catalog",
        service="日常保洁",
        details="地面清扫、家具除尘、厨房基础清洁",
        excluded="高空擦窗、拆洗家电",
        urgent=0,
        discount=0,
    )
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
    first = day().replace(day=1)
    end = (first + timedelta(days=65)).replace(day=1) - timedelta(days=1)
    call(
        "lead",
        "plan",
        worker=4,
        first=first.isoformat(),
        last=end.isoformat(),
        week="".join(
            map(
                str,
                sorted(
                    {
                        1,
                        2,
                        3,
                        4,
                        5,
                        (day() + timedelta(days=2)).isoweekday(),
                        (day() + timedelta(days=4)).isoweekday(),
                    }
                ),
            )
        ),
        starts="09:00",
        ends="17:00",
        salary=720000,
        trial=7,
        trialRate=90,
        overtime=4500,
    )
    with session() as db:
        db.execute(
            "UPDATE shifts SET status='出勤',actual=480,extra=CASE WHEN id%4=0 THEN 60 ELSE 0 END WHERE worker=4 AND start<?",
            (day().isoformat(),),
        )
    call("lead", "wages", worker=4, month=first.isoformat()[:7], state="草稿", rev=0)
    call(
        "user",
        "申诉",
        id=1,
        rev=6,
        body="未按菜单完成",
        category="服务质量",
        request="部分退费",
    )
    call("admin", "受理", id=1, rev=7)
    call(
        "admin",
        "办结",
        id=1,
        rev=8,
        body="同意退还部分服务费",
        refund=1800,
        channel="模拟失败",
    )
    call("5", "cert", cert="家政技能证 · 样例 005", expires="2030-08-31")


if __name__ == "__main__":
    seed()
    if os.getenv("HELIN_QA_PASSWORD"):
        demo_access.provision(True)
