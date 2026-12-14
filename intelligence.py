"""可复训的中文字符 2/3-gram 文本分类器，配合可审计的字段与约束。"""

import re, math
from collections import Counter
from datetime import date, timedelta

CORPUS = {
    "日常保洁": "打扫卫生 日常保洁 普通保洁 日常清洁 扫地拖地 擦桌子 洗碗 家庭保洁 清扫地板 钟点打扫 除尘 地面清洁 吸尘 例行清扫 保洁阿姨",
    "深度保洁": "深度清洁 深度保洁 装修开荒 开荒保洁 大扫除 清洗油烟机 顽固油污 除油垢 新房开荒 清洁死角 卫生死角 角落除垢 擦玻璃 清洗空调 厨房重油 清洁烟机",
    "整理收纳": "收纳整理 整理收纳 整理衣柜 叠衣服 衣物分类 物品归类 搬家整理 断舍离 收拾衣橱 整理房间 玩具归位 收拾杂物 整理书柜",
    "上门做饭": "上门做饭 做菜 烧饭 烧菜 晚饭 午饭 早饭 晚餐 早餐 午餐 做三餐 做一顿饭 煮饭 做家常菜 下厨 烹饪 做月子餐 做饭阿姨",
}


def grams(t):
    return Counter(t[i : i + k] for k in (2, 3) for i in range(len(t) - k + 1))


def train():
    model = {}
    for s, examples in CORPUS.items():
        counts = Counter()
        for phrase in examples.split():
            counts.update(grams(phrase))
        model[s] = counts
    return model


MODEL = train()
VOCAB = set().union(*MODEL.values())


def classify(q):
    feats = {g: n for g, n in grams(q).items() if g in VOCAB}
    if not feats:
        return "", 0
    scores = {
        s: sum(
            n * math.log((c[g] + 0.08) / (c.total() + len(VOCAB) * 0.08))
            for g, n in feats.items()
        )
        for s, c in MODEL.items()
    }
    best = max(scores, key=scores.get)
    prob = 1 / sum(math.exp(v - scores[best]) for v in scores.values())
    return (best if prob >= 0.62 else ""), round(prob * 100)


def one(items):
    unique = set(items)
    return unique.pop() if len(unique) == 1 else ""


def extract(q, today=None):
    today = today or date.today()
    q = q.strip()
    text = re.sub(
        r"(?:不要|不做|无需|不用|不需要|不想要|别)(?:(?!只要|只需|改成|只|要|但)[^，,；。 ])*",
        " ",
        q,
    )
    text = re.sub(r"不要|不需要", "", text)
    s, confidence = classify(text)
    hits = set()
    for part in re.split(r"和|、|以及|同时|还要|再|加上|或|，|,|并且|还需", text):
        label, _ = classify(part)
        if label:
            hits.add(label)
    hard = [
        k
        for k, words in CORPUS.items()
        if any(x in text for x in words.split() if x not in ("保洁阿姨", "做饭阿姨"))
    ]
    if len(set(hard) | hits) > 1 or (
        "收纳" in text and re.search("做饭|烧饭|下厨", text)
    ):
        s = ""
    if not s and not hits and not hard and "保洁" in text:
        s = "日常保洁"
    mode = one(
        k
        for k, r in [
            ("应急", "应急|临时|马上|紧急|急需|加急|尽快|现在"),
            ("长期", "长期|全职|住家|每周|每天"),
        ]
        if re.search(r, text)
    )
    days = [
        (today + timedelta(days=i)).isoformat()
        for i, a in enumerate(["今天", "明天", "后天"])
        if a in text
    ]
    days += re.findall(r"\d{4}-\d{2}-\d{2}", text)
    for m, d in re.findall(r"(\d{1,2})月(\d{1,2})[日号]", text):
        try:
            days.append(date(today.year, int(m), int(d)).isoformat())
        except ValueError:
            days.append("")
    periods = [
        p
        for p, r in [
            ("上午", "上午|早上"),
            ("下午", "下午|午后"),
            ("晚上", "晚上|傍晚"),
        ]
        if re.search(r, text)
    ]
    for h in re.findall(r"(\d{1,2})(?:点|:00)", text):
        if not periods and int(h) < 24:
            periods.append("上午" if int(h) < 12 else "下午" if int(h) < 18 else "晚上")
    years = re.search(r"(\d{1,2}|[一二三四五六七八九十])年(?:以上|经验|工作)", text)
    age = years[1] if years else "0"
    budget = re.search(r"(\d{1,5})\s*(?:块|元)", text)
    district = re.search(r"([\u4e00-\u9fa5]{2}区)", text)
    result = dict(
        service=s,
        day=one(days),
        period=one(periods),
        mode=mode,
        years=int(age) if age.isdigit() else "零一二三四五六七八九十".index(age),
        budget=int(budget[1]) if budget else 0,
        area=district[1] if district else "",
        pet=bool(re.search("有猫|有狗|有宠物|养猫|养狗", text)),
        confidence=confidence if s else 0,
    )
    result["missing"] = [
        v
        for k, v in [
            ("service", "服务"),
            ("day", "日期"),
            ("period", "时段"),
            ("mode", "用工类型"),
        ]
        if not result[k]
    ]
    return result


def rank(w):
    # 分值表示排序权重，不能作为履约成功概率
    score = round(
        max(0, 45 - w["km"] * 4) + w["rating"] * 7 + min(w["years"] * 2, 20), 1
    )
    return dict(
        score=score,
        reason=f"技能及排班符合 · {w['years']} 年经验 · {w['km']} km · 评分 {w['rating']}",
    )
