"""Character features and a reproducible multiclass margin ranker. No network calls."""

import re, random, unicodedata
from collections import defaultdict
from market import SERVICES, BASE, ALIASES, GROUPS

WORDS = """日常保洁 搞卫生 打扫卫生 打扫  保洁 家政 家务 清扫 清理房间 打扫屋子 家里脏 扫地拖地 钟点工 钟点阿姨 保洁阿姨 家里清洁 清理卫生 擦桌子 吸尘
深度保洁 大扫除 全屋深度清洁 卫生死角 彻底清洁 深度打扫 重度清洁
上门做饭 做菜 下厨 烧饭 烧菜 煮饭 炒菜 做饭 厨师 家常菜 做顿饭 做饭阿姨
整理收纳 收拾杂物 断舍离 收纳 整理 收拾房间 物品归类 屋子乱
空调清洗 空调 空调机 空调清理 冷气 挂机 柜机 空调消毒 洗空调 空条 空调有味 空调清冼 清洗空调
冰箱清洗 冰箱 电冰箱 冰柜 除霜 清理冰箱 冰箱除味 洗冰箱
油烟机清洗 烟机 油烟机 抽油烟机 吸油烟机 排烟罩 油烟机去油 清洗烟机
洗衣机清洗 洗衣机 滚筒 波轮 洗衣机除垢 洗衣机清理
厨房除油 厨房 油污 油渍 去油 重油 厨房去油 厨房油腻 油垢
卫生间除垢 卫生间 厕所 洗手间 浴室 卫浴 清洗厕所 厕所清洁 水垢
马桶清洁 马桶 坐便器 座便器 刷厕所 刷马桶
地面清洁 拖地 扫地 擦地 地板 地面
室内擦窗 玻璃 擦窗 窗户 洗窗 擦玻璃 窗玻璃 玻璃窗
纱窗清洗 纱窗 沙窗 洗纱窗
衣柜整理 衣柜 衣橱 衣帽间 收拾衣柜 整理衣服 衣服收纳
衬衫熨烫 衬衫 衬衣 衬衣皱了 烫衬衫
衣物熨烫 衣服皱了 熨衣服 烫衣服 熨烫 烫衣 熨斗
衣物折叠 叠衣服 叠衣 叠衣物
玩具收纳 玩具 玩具整理 收玩具
书架整理 书柜 书架 整理书籍 收拾书本
鞋柜整理 鞋柜 整理鞋子
新房开荒 新房 开荒 新居 装修后清洁 开荒保洁 新家开荒 装修完
退租保洁 退房 退租 交房 租房退房
入住保洁 入住 入住前 搬入新家
搬家打包 搬家 装箱 打包行李 装箱打包 搬迁
搬家拆包 拆箱 拆包 搬家拆箱
沙发清洗 沙发 布艺沙发 沙發 沙法 洗沙发
地毯清洗 地毯 地垫 地毡 洗地毯
床垫除螨 床垫 除螨 螨虫 除满 床褥
窗帘清洗 窗帘 窗廉 洗窗帘
床品换洗 被套 床单 四件套 床品 换床单
绿植浇水 浇花 浇水 养花 花草 绿植
食材采购 买菜 采购 代买食材 代购蔬菜
早餐制作 早餐 早饭 做早饭
午餐制作 午餐 中饭 午饭 做午饭
晚餐制作 晚餐 晚饭 做晚饭
猫砂盆清洁 猫砂 猫厕所 铲屎 猫砂盆
宠物区清洁 狗窝 猫窝 宠物用品
玄关保洁 玄关 门厅
水槽清洁 水槽 洗菜池 洗碗池
洗手台清洁 洗手池 盥洗台 台盆
灶台清洁 灶台 燃气灶 煤气灶
阳台保洁 阳台 生活阳台
衣物手洗 手洗 洗衣服 手洗衣服
箱包除尘 皮包 手提包 箱包
木地板护理 地板打蜡 木地板"""
LABELS = BASE + SERVICES
LEX = {s: {s} for s in LABELS}
for row in WORDS.splitlines():
    label, *words = row.split()
    LEX[label].update(words)
for a, s in ALIASES.items():
    LEX[s].add(a)
for s in SERVICES:
    obj = re.sub("清洗|清洁|整理|收纳|除尘|保洁|洗护|护理|制作|除垢|清扫", "", s)
    if len(obj) >= 2:
        LEX[s].add(obj)
GROUP = {s: g[1:] for g in GROUPS for s in g[1:]}
BROAD = {
    "衣服": "衣物手洗 衣物熨烫 衣物折叠 衣柜整理 换季收纳",
    "衣物": "衣物手洗 衣物分类 衣物熨烫 衣物晾晒",
    "厨房": "厨房除油 灶台清洁 橱柜清洁 厨房收纳 油烟机清洗",
    "清洗": "空调清洗 冰箱清洗 洗衣机清洗 油烟机清洗 沙发清洗",
    "清洁": "日常保洁 深度保洁 厨房除油 卫生间除垢",
    "家电": "空调清洗 冰箱清洗 洗衣机清洗 油烟机清洗",
    "吃饭": "上门做饭 午餐制作 晚餐制作",
    "窗": "室内擦窗 窗帘清洗 纱窗清洗 窗槽清洁",
    "洗": "空调清洗 沙发清洗 衣物手洗",
    "保": "日常保洁 深度保洁",
    "整理": "整理收纳 衣柜整理 书架整理 玩具收纳",
    "收纳": "整理收纳 换季收纳 厨房收纳 玩具收纳",
    "做饭": "上门做饭 早餐制作 午餐制作 晚餐制作",
    "打扫": "日常保洁 深度保洁 卧室保洁",
    "保洁": "日常保洁 深度保洁 退租保洁",
    "空": "空调清洗 空房清扫",
    "空调": "空调清洗",
    "床": "床垫除螨 床品换洗",
    "洗衣": "衣物手洗 洗衣机清洗",
    "冰": "冰箱清洗",
    "饭": "上门做饭 早餐制作 午餐制作 晚餐制作",
}


def clean(q):
    q = unicodedata.normalize("NFKC", q).lower()
    q = re.sub(
        r"(?:不要|不用|不需要|不做|无需|别|不是|取消)(?:(?!只要|只|改成|但|换成|而是|，|,|。|；).)*",
        " ",
        q,
    )
    return re.sub(
        r"麻烦|帮我|我想|找人|一下|请问|上门服务|需要|有没有|给我|能否|家里的|能不能|\s+",
        "",
        q,
    )


def feats(q):
    return {q[i : i + n] for n in (1, 2, 3) for i in range(len(q) - n + 1)}


def train(epochs=6):
    examples = []
    for label in LABELS:
        for word in sorted(LEX[label]):
            examples.append((label, sorted(feats(word))))
            if len(word) > 2:
                examples.append((label, sorted(feats("帮忙" + word + "一下"))))
    rng = random.Random(19)
    weights = defaultdict(dict)
    history = []
    for epoch in range(epochs):
        rng.shuffle(examples)
        changes = 0
        for target, words in examples:
            scores = defaultdict(float)
            for w in words:
                for label, value in weights[w].items():
                    scores[label] += value
            wrong = max(
                (x for x in scores if x != target), key=scores.get, default=None
            )
            loss = 1 + max(0, scores.get(wrong, 0)) - scores[target]
            if loss > 1e-7:
                changes += 1
                for w in words:
                    step = loss / (2 * len(words))
                    weights[w][target] = weights[w].get(target, 0) + step
                    if wrong:
                        weights[w][wrong] = weights[w].get(wrong, 0) - step
        history.append(changes)
    return dict(weights), history, len(examples)


MODEL, HISTORY, SAMPLES = train()


def rank(text, active, model=MODEL):
    q = clean(text)
    if not q or re.search("维修|修理|安装|加氟|疏通|回收|搬运|买空调|修空调|钟点房", q):
        return []
    if q in BROAD:
        return [s for s in BROAD[q].split() if s in active]
    grams = feats(q)
    learned = defaultdict(float)
    for w in sorted(grams):
        for s, v in model.get(w, {}).items():
            learned[s] += v
    hits = []
    for s in LABELS:
        if s not in active:
            continue
        exact = max((len(x) for x in LEX[s] if x in q), default=0)
        prefix = len(q) >= 2 and q in s
        overlap = len(set(s) & set(q))
        near = (
            len(q) >= 3
            and overlap >= max(3, len(s) - 1)
            and any(q[i : i + 2] in s for i in range(len(q) - 1))
        )
        score = learned[s]
        if exact or prefix or near or (overlap >= 2 and score >= 0.68):
            hits.append(
                (exact * 6 + int(prefix) * 3 + int(near) * 2 + min(2, score), s)
            )
    hits.sort(reverse=True)
    return [s for _, s in hits[:6]]


def enrich(r, text, active, prior):
    q = clean(text)
    candidates = rank(text, active)
    parts = [p for p in re.split("或是|或者|还是|[和、或]|同时|以及|还要|并且", q) if p]
    conflict = (
        len(parts) > 1 and len({x[0] for p in parts if (x := rank(p, active))}) > 1
    )
    explicit = [s for s in LABELS if s in q]
    if explicit and any(s not in active for s in explicit):
        r["service"] = ""
    elif (
        re.search("维修|修理|安装|加氟|疏通|回收|搬运|买空调|修空调|钟点房", q) or not q
    ):
        r["service"] = ""
        candidates = []
    elif (
        conflict
        or len(explicit) > 1
        or q
        in (
            "清洗",
            "清洁",
            "家电",
            "窗",
            "洗",
            "保",
            "空",
            "饭",
            "衣服",
            "衣物",
            "洗衣",
            "床",
        )
    ):
        r["service"] = ""
    elif len(explicit) == 1:
        r["service"] = explicit[0]
    elif candidates and not explicit:
        r["service"] = candidates[0]
    elif r["service"] not in active:
        r["service"] = ""
    if r["service"]:
        candidates = [r["service"]] + [s for s in candidates if s != r["service"]]
    if not candidates and not explicit:
        candidates = [
            s
            for s in r.get("alternatives", [])
            if s in active and q and s == r["service"]
        ]
    if (
        not conflict
        and candidates
        and len(candidates) < 3
        and q not in BROAD
        and not explicit
    ):
        candidates.extend(
            s
            for s in GROUP.get(candidates[0], [])
            if s in active and s not in candidates
        )
    r["suggestions"] = candidates[:5]
    r["alternatives"] = r["suggestions"]
    r["missing"] = [k for k in r["missing"] if k != "服务"]
    if not r["service"]:
        r["missing"].insert(0, "服务")
        r["confidence"] = 0
    r["question"] = (
        "请补充或确认" + "、".join(r["missing"])
        if r["missing"]
        else "请核对已提取条件，再选择人员"
    )
    r["shortQuery"] = bool(
        candidates
        and not prior
        and not r.get("day")
        and not r.get("mode")
        and not r.get("period")
        and not any(k in r["missing"] for k in ["唯一城市", "唯一区域"])
        and not re.search(
            "今天|明天|后天|上午|下午|早上|晚上|临时|应急|长期|每周|每天|星期|周[一二三四五六日]|点|月|号|[:：]|年|预算|元|公里|小时|星|有猫|有狗|养宠",
            text,
        )
    )
    return r
