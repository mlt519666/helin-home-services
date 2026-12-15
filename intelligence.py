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


# Character TF-IDF retrieval over short descriptions complements the classifier.
PROTOTYPES = {
    "日常保洁": [
        "清扫客厅房间卫生",
        "擦地板抹桌子",
        "清理灰尘扫拖地面",
        "家务地面吸尘",
    ],
    "深度保洁": [
        "新房装修后全屋精细大扫除",
        "油烟机去油垢清洗",
        "玻璃窗清洁死角",
        "厨房重油污深度去渍",
    ],
    "上门做饭": [
        "准备一家人的饭菜",
        "一日三餐营养家常菜",
        "做两菜一汤上门烧菜",
        "做一桌晚饭家宴",
    ],
    "整理收纳": [
        "衣橱换季衣物分类",
        "搬家打包物品归置",
        "收拾衣服折叠收纳",
        "整理房间杂物玩具",
    ],
}


def retrieve(text):
    docs = [(k, grams(s)) for k, v in PROTOTYPES.items() for s in v]
    df = Counter(g for _, doc in docs for g in doc)

    def weight(g):
        return math.log((len(docs) + 1) / (df[g] + 1)) + 1

    def vector(v):
        vec = {g: n * weight(g) for g, n in v.items() if g in df}
        norm = math.sqrt(sum(x * x for x in vec.values())) or 1
        return {g: x / norm for g, x in vec.items()}

    q = vector(grams(text))
    sim = {k: 0 for k in PROTOTYPES}
    for k, doc in docs:
        sim[k] = max(sim[k], sum(q.get(g, 0) * x for g, x in vector(doc).items()))
    return sorted(sim.items(), key=lambda x: -x[1])


def numeral(v):
    if v.isdigit():
        return int(v)
    n = "零一二三四五六七八九"
    v = v.replace("两", "二")
    total = val = 0
    for x in v:
        if x in n:
            val = n.index(x)
        else:
            total += (val or 1) * {"十": 10, "百": 100, "千": 1000, "万": 10000}[x]
            val = 0
    return total + val


def understand(text, today, context=None):
    q = text.strip()
    prior = context if isinstance(context, dict) else {}
    if re.search("重新开始|重新来|清空", q):
        prior = {}
    numeric = r"([零一二两三四五六七八九十百千万\d]{1,6})"
    clean = re.sub(
        numeric + r"(?=\s*(?:块|元|年经验|年以上|个?小时|点|次))",
        lambda m: str(numeral(m[1])),
        q,
    )
    clean = (
        clean.replace("大后天", (today + timedelta(days=3)).isoformat())
        .replace("明早", "明天早上")
        .replace("明晚", "明天晚上")
        .replace("今晚", "今天晚上")
    )
    clean = re.sub(
        r"(?:不是|不要|不需要|无需|不用|别)(?:做饭|做菜|打扫|保洁|收纳|临时|长期|应急|深度保洁|日常保洁)(?=要|改为|只|而是|换成|，|,|。|$)",
        "",
        clean,
    )
    clean = re.sub(r"没有宠物|没有猫|没有狗|无宠物", "无宠", clean)
    r = extract(clean, today)
    ranked = retrieve(clean)
    amb = bool(re.search("或者|还是|或|、|同时|并且|和|以及", clean))
    if (
        not r["service"]
        and not amb
        and not re.search("不要|不用|无需|别", clean)
        and ranked[0][1] > 0.34
        and ranked[0][1] - ranked[1][1] > 0.12
    ):
        r["service"] = ranked[0][0]
        r["confidence"] = round(ranked[0][1] * 100)
    if amb:
        options = set()
        for part in re.split("或者|还是|或|、|同时|并且|和|以及", clean):
            label = extract(part, today)["service"]
            if label:
                options.add(label)
        if len(options) > 1:
            r["service"] = ""
            r["confidence"] = 0
    ds = []
    for mod, w in re.findall(r"(下下|下|这|本)?(?:周|星期)([一二三四五六日天])", clean):
        delta = "一二三四五六日".index(w.replace("天", "日")) - today.weekday()
        delta += (
            14 if mod == "下下" else 7 if mod == "下" or (not mod and delta < 0) else 0
        )
        ds.append((today + timedelta(days=delta)).isoformat())
    if "周末" in clean and not ds and not r["day"]:
        r["day"] = ""
    if ds:
        r["day"] = one(ds + ([r["day"]] if r["day"] else []))
    if r["day"]:
        try:
            if date.fromisoformat(r["day"]) < today:
                r["day"] = ""
        except ValueError:
            r["day"] = ""
    r["start"] = ""
    hours = re.findall(r"(?<!\d)(\d{1,2})(?:点(半|\d{1,2}分?)?|:(\d\d))", clean)
    if len(hours) == 1:
        h, v, m = hours[0]
        h = int(h)
        mm = 30 if v == "半" else int(m or v.strip("分") or 0)
        if re.search("下午|晚上|傍晚", clean) and 1 <= h < 12:
            h += 12
        if h < 24 and mm < 60:
            r["start"] = f"{h:02d}:{mm:02d}"
            r["period"] = "上午" if h < 12 else "下午" if h < 18 else "晚上"
        else:
            r["period"] = ""
    elif hours:
        r["period"] = ""
    duration = re.search(r"(\d{1,2})(?:个)?小时(半)?", clean)
    r["minutes"] = (
        int(duration[1]) * 60 + int(bool(duration[2])) * 30 if duration else 120
    )
    if not r["budget"]:
        b = re.search("预算(?:不超过|最多|是|在)?" + numeric, clean)
        if b:
            r["budget"] = numeral(b[1])
    r["step"] = 1 if "每天" in clean else 7
    repeat = re.search(r"(\d+)次", clean)
    r["count"] = int(repeat[1]) if repeat and r["mode"] == "长期" else 1
    if "月预算" in clean:
        r["monthly"] = r["budget"]
        r["budget"] = 0
    hints = {
        "service": "保洁|家务|饭|菜|整理|收纳|清洗|清洁|打扫|开荒",
        "day": "天|星期|周|日|号|[0-9]-",
        "mode": "应急|全职|长期|临时|紧急|住家|每周|每天",
        "period": "上午|下午|早上|晚上|点|:|早|晚",
        "start": "点|:|上午|下午|晚上",
        "years": "年",
        "budget": "元|预算|块",
        "area": "区",
        "pet": "猫|狗|宠",
        "minutes": "小时",
        "step": "每天|每周",
        "count": "次",
        "monthly": "月预算",
    }
    for k, pattern in hints.items():
        if (
            k in prior
            and not re.search(pattern, clean)
            and (not r.get(k) or k in ("step", "minutes", "count"))
        ):
            r[k] = prior[k]
    if r.get("mode") != "长期":
        r["count"] = 1
        r["monthly"] = 0
    if (
        prior.get("start")
        and not hours
        and not re.search("上午|下午|晚上|早上|傍晚", clean)
    ):
        r["start"] = prior["start"]
    if not r.get("service"):
        r["confidence"] = 0
    r["missing"] = [
        v
        for k, v in [
            ("service", "服务"),
            ("day", "日期"),
            ("period", "时段"),
            ("mode", "用工类型"),
        ]
        if not r.get(k)
    ]
    r["question"] = (
        "请补充或确认" + "、".join(r["missing"])
        if r["missing"]
        else "请核对已提取条件，再选择人员"
    )
    r["alternatives"] = [s for s, v in ranked if v > 0.16][:2]
    return r
