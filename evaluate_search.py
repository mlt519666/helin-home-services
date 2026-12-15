"""Fixed synthetic, non-blind comparisons. Baseline is the v0.5 public parse path."""

from benchmark import corpus, TODAY
from market import resolve
from intelligence import understand
from search_ai import train, enrich, LABELS, rank
import json
from collections import Counter

CASES = """空调清洗 冷气有怪味 空条清洗 挂机太脏 清理空调滤网
上门做饭 家里来客人想烧菜 想请人下厨 帮忙做顿饭 找个做饭的阿姨
日常保洁 家里太脏想搞卫生 打扫下房间 找钟点工 保洁
冰箱清洗 冰柜有异味 给电冰箱除霜 冰箱清冼
衣柜整理 衣橱乱糟糟 帮忙收拾衣帽间 衣柜太满
油烟机清洗 排烟罩很油 吸油烟机去污 烟机清理
室内擦窗 窗户很脏 玻璃全是灰 擦下窗
地毯清洗 地垫有污渍 地毡清理 地毯清理
绿植浇水 出差代浇花 绿植缺水 花草要浇水
猫砂盆清洁 帮忙铲屎 猫厕所脏了 换猫砂
床垫除螨 床垫有螨虫 给床褥除满 床上除螨
马桶清洁 坐便器有污渍 座便器脏了 刷下马桶
厨房除油 厨房满是油渍 清理厨房的油污 去除厨房油垢
新房开荒 刚装修完要打扫 新房清洁 开荒
退租保洁 准备交房 退房清扫 退租前打扫
衣物熨烫 帮忙烫衣服 熨一下衣服
衬衫熨烫 衬衫有褶皱
食材采购 代买菜 帮我采购食材 顺便代购蔬菜
沙发清洗 沙法有污渍 清理布艺沙发 洗下沙发
窗帘清洗 清洁窗廉 拆洗窗帘 洗一下窗帘
洗衣机清洗 清洗滚筒 洗衣机有异味 波轮清洗"""


def evaluate():
    queries = [
        (q, row.split()[0]) for row in CASES.splitlines() for q in row.split()[1:]
    ]
    result = dict(n=len(queries), rounds=[])
    for epochs in (0, 1, 3, 6):
        model, updates, n = train(epochs)
        first = top3 = 0
        errors = []
        for q, s in queries:
            r = resolve(understand(q, TODAY), q)
            if not epochs:
                items = [r["service"]] + [
                    x for x in r["alternatives"] if x != r["service"]
                ]
            else:
                items = rank(q, LABELS, model)
            if items and items[0] == s:
                first += 1
            else:
                errors.append([q, s, items[:1]])
            if s in items[:3]:
                top3 += 1
        result["rounds"].append(dict(epochs=epochs, first=first, top3=top3))
    result.update(updates=updates, examples=n, misses=errors)
    counts = Counter()
    for tag, q, p, expected in corpus():
        r = enrich(resolve(understand(q, TODAY, p), q, p), q, LABELS, p)
        counts[
            "correct" if all(r[k] == v for k, v in expected.items()) else "wrong"
        ] += 1
    result["regression"] = counts
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    evaluate()
