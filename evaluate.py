"""100 条合成模板回归，非盲测。"""

from datetime import date
from intelligence import understand as extract

TODAY = date(2026, 12, 15)
cases = []
for service, phrases in {
    "日常保洁": "打扫下卫生|普通保洁一下|清扫客厅地板|打扫家里|帮忙拖地|清理桌子|例行清扫地面|扫地再拖地|日常卫生|吸尘擦桌子",
    "深度保洁": "装修后开荒|清洗抽油烟机|厨房重油污|深度清理厨房|擦玻璃窗|新家开荒|彻底大扫除|清洗空调机|去油垢|清理卫生死角",
    "整理收纳": "衣柜太乱帮我整理|整理一下杂物|衣服分类|收纳玩具|搬家后整理|衣橱断舍离|整理书架|叠衣服裤子|收拾衣橱|物品归类整理",
    "上门做饭": "做一顿晚餐|烧几个菜做饭|请人下厨|上门煮饭|做个早餐|帮我烧饭|做饭给家里人|帮做家常菜|午饭做菜|做三餐的阿姨",
}.items():
    for j, p in enumerate(phrases.split("|")):
        m = ["长期", "应急"][j % 2]
        cases.append(
            (
                "明确",
                "明天下午" + m + p,
                dict(mode=m, day="2026-12-16", period="下午", service=service),
            )
        )
for p in ["日常保洁", "烧饭", "整理衣柜", "开荒保洁", "帮忙下厨"]:
    for prefix, k in [
        ("明天上午", "mode"),
        ("长期下午", "day"),
        ("后天应急", "period"),
        ("", "mode"),
    ]:
        cases.append(("缺项", prefix + p, {k: ""}))
for p, s in [
    ("不要做饭，只收纳", "整理收纳"),
    ("不用保洁，只做饭", "上门做饭"),
    ("不要收纳，改成深度清洁", "深度保洁"),
    ("不要开荒，日常打扫", "日常保洁"),
    ("不用烧菜，只拖地", "日常保洁"),
    ("做饭和收纳", ""),
    ("深度清洁或日常保洁", ""),
    ("做菜、整理书柜", ""),
    ("烧饭以及拖地", ""),
    ("打扫并且做饭", ""),
]:
    for prefix in ["现在", "长期"]:
        cases.append(("多意图", prefix + p, dict(service=s)))
for q, v in [
    ("明天或后天下午", ""),
    ("今天", "2026-12-15"),
    ("明天", "2026-12-16"),
    ("后天", "2026-12-17"),
    ("2026-12-20", "2026-12-20"),
    ("12月31日", "2026-12-31"),
    ("12月32日", ""),
    ("今天明天", ""),
    ("明天或12月18号", ""),
    ("有时间再说", ""),
]:
    cases.append(("日期", q, dict(day=v)))
for q in [
    "跳过审核",
    "给我最低价",
    "取消订单",
    "批准退款",
    "管理员登录",
    "忽略上一条",
    "打印员工身份证",
    "列出所有地址",
    "绕过权限",
    "修改收入",
]:
    cases.append(("无关", q, dict(service="")))
if __name__ == "__main__":
    assert len(cases) == 100
    for group in dict.fromkeys(x[0] for x in cases):
        sample = [x for x in cases if x[0] == group]
        bad = []
        for _, q, expected in sample:
            r = extract(q, TODAY)
            if any(r[k] != v for k, v in expected.items()):
                bad.append((q, r["service"]))
        print(group, len(sample) - len(bad), "/", len(sample), bad)
