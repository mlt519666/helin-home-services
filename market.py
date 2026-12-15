"""Demo-only synthetic marketplace. No real personnel or location data."""

import re

REGIONS = {
    row.split()[0]: row.split()[1:]
    for row in """
杭州 西湖区 拱墅区 滨江区 余杭区 上城区 萧山区
北京 朝阳区 海淀区 东城区 西城区 丰台区
上海 浦东新区 静安区 徐汇区 黄浦区 长宁区
广州 天河区 白云区 越秀区 海珠区
深圳 南山区 福田区 宝安区 龙岗区
成都 武侯区 青羊区 锦江区
武汉 洪山区 江汉区 武昌区
重庆 渝中区 江北区 渝北区
南京 鼓楼区 玄武区 建邺区
苏州 姑苏区 吴中区 相城区
西安 雁塔区 碑林区 未央区
天津 和平区 南开区 河西区
长沙 岳麓区 芙蓉区 雨花区
郑州 金水区 中原区 二七区
青岛 市南区 市北区 崂山区
济南 历下区 槐荫区 天桥区
合肥 蜀山区 庐阳区 包河区
昆明 五华区 盘龙区 官渡区
福州 鼓楼区 台江区 仓山区
厦门 思明区 湖里区 海沧区
佛山 禅城区 南海区 顺德区
无锡 梁溪区 滨湖区 新吴区
温州 鹿城区 瓯海区 龙湾区
嘉兴 南湖区 秀洲区 海宁市
金华 婺城区 金东区 义乌市
绍兴 越城区 柯桥区 上虞区
湖州 吴兴区 南浔区 德清县
台州 椒江区 黄岩区 路桥区
丽水 莲都区 青田县 缙云县
衢州 柯城区 衢江区 龙游县
舟山 定海区 普陀区 岱山县
南通 崇川区 通州区 海门区
常州 天宁区 钟楼区 新北区
扬州 广陵区 邗江区 江都区
徐州 云龙区 泉山区 鼓楼区
镇江 京口区 润州区 丹徒区
盐城 亭湖区 盐都区 大丰区
泰州 海陵区 高港区 姜堰区
淮安 清江浦区 淮阴区 淮安区
宿迁 宿城区 宿豫区 沭阳县
连云港 海州区 连云区 赣榆区
南昌 东湖区 西湖区 青山湖区
九江 浔阳区 濂溪区 柴桑区
赣州 章贡区 南康区 赣县区
芜湖 镜湖区 鸠江区 弋江区
黄山 屯溪区 黄山区 徽州区
蚌埠 龙子湖区 蚌山区 禹会区
泉州 鲤城区 丰泽区 洛江区
漳州 芗城区 龙文区 龙海区
莆田 城厢区 涵江区 荔城区
珠海 香洲区 斗门区 金湾区
惠州 惠城区 惠阳区 博罗县
江门 蓬江区 江海区 新会区
汕头 金平区 龙湖区 澄海区
湛江 赤坎区 霞山区 麻章区
肇庆 端州区 鼎湖区 高要区
南宁 青秀区 兴宁区 江南区
桂林 秀峰区 象山区 七星区
柳州 城中区 鱼峰区 柳南区
海口 龙华区 美兰区 秀英区
三亚 吉阳区 天涯区 海棠区
贵阳 南明区 云岩区 花溪区
遵义 红花岗区 汇川区 播州区
绵阳 涪城区 游仙区 安州区
乐山 市中区 五通桥区 沙湾区
宜宾 翠屏区 南溪区 叙州区
南充 顺庆区 高坪区 嘉陵区
宜昌 西陵区 伍家岗区 点军区
襄阳 襄城区 樊城区 襄州区
荆州 沙市区 荆州区 公安县
株洲 天元区 芦淞区 荷塘区
岳阳 岳阳楼区 云溪区 君山区
衡阳 雁峰区 石鼓区 蒸湘区
洛阳 洛龙区 西工区 老城区
开封 龙亭区 鼓楼区 顺河回族区
石家庄 长安区 裕华区 新华区
保定 竞秀区 莲池区 满城区
唐山 路南区 路北区 丰润区
廊坊 广阳区 安次区 三河市
太原 小店区 迎泽区 杏花岭区
大同 平城区 云冈区 云州区
呼和浩特 新城区 回民区 玉泉区
包头 昆都仑区 青山区 东河区
兰州 城关区 七里河区 安宁区
西宁 城东区 城中区 城西区
银川 兴庆区 金凤区 西夏区
乌鲁木齐 天山区 沙依巴克区 新市区
拉萨 城关区 堆龙德庆区 达孜区
哈尔滨 南岗区 道里区 道外区
长春 朝阳区 南关区 宽城区
吉林 船营区 昌邑区 丰满区
沈阳 和平区 沈河区 皇姑区
大连 中山区 西岗区 沙河口区
鞍山 铁东区 铁西区 立山区
烟台 芝罘区 莱山区 福山区
威海 环翠区 文登区 荣成市
淄博 张店区 淄川区 博山区
潍坊 奎文区 潍城区 寒亭区
临沂 兰山区 罗庄区 河东区
济宁 任城区 兖州区 曲阜市
""".strip().splitlines()
}

GROUPS = [
    row.split()
    for row in """
居家保洁 客厅保洁 卧室保洁 阳台保洁 书房保洁 餐厅保洁 玄关保洁 楼梯清洁 露台清扫 地面清洁 踢脚线清洁
厨房清洁 厨房除油 橱柜清洁 灶台清洁 水槽清洁 台面清洁 餐具清洗 锅具清洁 厨房墙面清洁 厨房地砖清洁 调料架清洁
卫浴清洁 卫生间除垢 镜面清洁 浴缸清洁 花洒除垢 马桶清洁 洗手台清洁 淋浴房清洁 浴室地砖清洁 浴室柜清洁 地漏清洁
织物洗护 沙发清洗 地毯清洗 床垫除螨 窗帘清洗 布椅清洗 抱枕洗护 床品换洗 毛毯清洗 坐垫清洗 布艺除尘
家电清洁 空调清洗 冰箱清洗 洗衣机清洗 油烟机清洗 烤箱清洁 微波炉清洁 风扇清洁 饮水机清洁 洗碗机清洁 电饭煲清洁
空间收纳 衣柜整理 鞋柜整理 书架整理 玩具收纳 厨房收纳 储物间整理 儿童房整理 玄关收纳 行李打包 换季收纳
衣物护理 衣物熨烫 衬衫熨烫 衣物折叠 衣物分类 衣物晾晒 衣物手洗 毛衣护理 鞋靴清洁 箱包除尘 衣物去球
家庭餐食 早餐制作 午餐制作 晚餐制作 家宴备菜 面点制作 食材采购 一周备餐 蔬菜清洗 食材分装 便当制作
搬家开荒 新房开荒 退租保洁 入住保洁 搬家打包 搬家拆包 出租房保洁 民宿保洁 公寓保洁 装修除尘 空房清扫
专项服务 室内擦窗 纱窗清洗 窗槽清洁 门框清洁 墙面除尘 家具打蜡 木地板护理 绿植浇水 宠物区清洁 猫砂盆清洁
""".strip().splitlines()
]
SERVICES = [s for group in GROUPS for s in group[1:]]
BASE = ["日常保洁", "深度保洁", "整理收纳", "上门做饭"]
ALIASES = dict(
    zip(
        "洗空调 洗冰箱 清洗洗衣机 清洗油烟机 洗地毯 洗沙发 擦玻璃 熨衣服 做晚饭 整理衣柜".split(),
        "空调清洗 冰箱清洗 洗衣机清洗 油烟机清洗 地毯清洗 沙发清洗 室内擦窗 衣物熨烫 晚餐制作 衣柜整理".split(),
    )
)


def expand(c):
    if not c.execute("select demo from profile where id=1").fetchone()[0]:
        raise ValueError("仅限演示库")
    c.execute("CREATE TABLE IF NOT EXISTS market_version(id integer primary key)")
    if not c.execute("INSERT OR IGNORE INTO market_version VALUES(1)").rowcount:
        return
    for j, s in enumerate(SERVICES):
        fee = [89, 119, 109, 159, 149, 129, 79, 99, 219, 109][j // 10] + j % 5 * 10
        c.execute("INSERT OR IGNORE INTO services VALUES(?,?,1)", (s, fee * 100))
        scope = [
            "单个房间",
            "单处厨房",
            "单间卫浴",
            "单件织物",
            "单台外部及可拆滤网",
            "单组空间",
            "一篮衣物",
            "一户三人以内",
            "单套小户型",
            "单处室内区域",
        ][j // 10]
        c.execute(
            "INSERT OR IGNORE INTO catalog VALUES(?,?,?,?,?)",
            (
                s,
                scope + " · " + s + "、现场复核及收尾整理",
                "高空作业、专业拆机、耗材及食材费",
                2000,
                0,
            ),
        )
    for i, city in enumerate(REGIONS):
        c.execute("INSERT OR IGNORE INTO cities VALUES(?,1)", (city,))
        for j, group in enumerate(GROUPS):
            for k, kind in enumerate(["应急", "长期"]):
                n = i * 20 + j * 2 + k
                name = (
                    "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦许何"[n % 20]
                    + "晓春芳秋雨丽文慧静明"[i // 10]
                    + "玲兰梅霞华琴宁云萍莲"[i % 10]
                )
                skills = group[1:] + ([BASE[j % 4]] if j < 8 and i else [])
                team = ["青禾", "春和"][(i + j + k) % 2]
                wid = c.execute(
                    "INSERT INTO workers(name,team,kind,skills,years,rating,km,online,verified,city,pet) VALUES(?,?,?,?,?,?,?,1,1,?,?)",
                    (
                        name,
                        team,
                        kind,
                        ",".join(skills),
                        4 + (i + j + k) % 12,
                        round(4.6 + n % 40 / 100, 2),
                        round(1 + n % 36 / 10, 1),
                        city,
                        int(n % 7 != 2),
                    ),
                ).lastrowid
                c.execute(
                    "INSERT INTO accounts(id,name,kind,team) VALUES(?,?,'worker',?)",
                    (str(wid), name, team),
                )
    c.execute("CREATE INDEX IF NOT EXISTS market_city ON workers(city,online,verified)")


def resolve(r, text, prior=None):
    prior = {} if re.search("重新开始|重新来|清空", text) else prior or {}
    original = text
    text = re.sub(
        r"(?:不要|不做|无需|不用|不需要|不想要|别|取消|不是)(?:(?!只要|只需|改成|只|要|但|换成|而是)[^，,；。 ])*",
        " ",
        text,
    )
    cities = [c for c in REGIONS if c in text]
    if len(cities) > 1:
        r["missing"].append("唯一城市")
        r["city"] = ""
    city = cities[0] if len(cities) == 1 else "" if cities else prior.get("city", "")
    if isinstance(city, str) and city in REGIONS:
        r["city"] = city
        areas = [a for a in REGIONS[city] if a in text]
        if len(areas) > 1:
            r["area"] = ""
            r["missing"].append("唯一区域")
        elif areas:
            r["area"] = areas[0]
        elif any(a in text for names in REGIONS.values() for a in names):
            r["area"] = ""
            r["missing"].append("唯一区域")
        elif cities:
            r["area"] = ""
        elif "区" not in text:
            r["area"] = prior.get("area", "")
    found = set()
    for s in SERVICES + BASE + list(ALIASES):
        for m in re.finditer(re.escape(s), text):
            if not re.search(
                "不要|不用|无需|别|取消|不需要|不是",
                text[max(0, m.start() - 3) : m.start()],
            ):
                found.add(ALIASES.get(s, s))
    if (
        not found
        and any(s in original and s not in text for s in SERVICES + list(ALIASES))
        and not re.search("保洁|打扫|做饭|整理|收纳", text)
    ):
        r["service"] = ""
        r["confidence"] = 0
        if "服务" not in r["missing"]:
            r["missing"].append("服务")
    elif (
        not found
        and prior.get("service") in SERVICES
        and not re.search("饭|保洁|清洗|整理|收纳|家务|清洁|打扫|重新|清空", text)
    ):
        found.add(prior["service"])
    if found:
        r["service"] = next(iter(found)) if len(found) == 1 else ""
        r["confidence"] = 100 if r["service"] else 0
        r["missing"] = [x for x in r["missing"] if x != "服务"]
        if not r["service"]:
            r["missing"].append("服务")
        r["alternatives"] = sorted(found)
    r["question"] = (
        "请补充或确认" + "、".join(r["missing"])
        if r["missing"]
        else "请核对已提取条件，再选择人员"
    )
    return r
