# 禾邻家政 · 应急抢单与四端协作 v0.7

**[打开在线版 · helin-home-services.onrender.com](https://helin-home-services.onrender.com/)** ｜ [账号激活、训练结果与复验](docs/11-四端激活与模糊检索.md)

<!-- architecture-playbook:start -->
## Architecture & Playbook

[跨项目选型](https://github.com/mlt519666/engineering-playbook) · [专项库](https://github.com/mlt519666/workflow-engineering-playbook) · [PRD 触发矩阵](https://github.com/mlt519666/workflow-engineering-playbook/blob/13905505acc1db90ed2a61a7f8fee34df8c777cb/prd-trigger-matrix.md) · [源码演进与反向溯源](https://github.com/mlt519666/workflow-engineering-playbook/blob/13905505acc1db90ed2a61a7f8fee34df8c777cb/cases/evolution.md)

基线 `6f03f44`。原生微信与 Web 分角色展示，Python 标准库配 SQLite WAL 支持单机私有运行。离线召回后再校验资格与档期，读侧按权限和版本复用快照，写侧在事务内裁决竞争。持续多机写入需重新设计数据库与事件交付。

[本机性能复验](https://github.com/mlt519666/workflow-engineering-playbook/blob/13905505acc1db90ed2a61a7f8fee34df8c777cb/evidence/results.md) · [前端改版模板](https://github.com/mlt519666/workflow-engineering-playbook/tree/13905505acc1db90ed2a61a7f8fee34df8c777cb/templates/frontend) · [并发模板](https://github.com/mlt519666/workflow-engineering-playbook/tree/13905505acc1db90ed2a61a7f8fee34df8c777cb/templates/backend-concurrency) · [Agent Skill](https://github.com/mlt519666/workflow-engineering-playbook/blob/13905505acc1db90ed2a61a7f8fee34df8c777cb/agent-skills/workflow-architecture/SKILL.md)

三轮大目录测试每轮 10 并发读 60 次，P99 为 453.42–464.46 ms，成功正文 38.478–40.123 MiB/s。仅代表本机回环。详见 [第 1 轮](docs/bench-v7-1.json)、[第 2 轮](docs/bench-v7-2.json)、[第 3 轮](docs/bench-v7-3.json)。经验库需相应访问权限。
<!-- architecture-playbook:end -->

在登录页下方选顾客、应急员工、长期员工、机构负责人或管理后台。每个浏览器有独立的体验数据。退出后在同一浏览器切换身份，可接续查看同一笔订单。需要手机、电脑共同操作时，请使用共享区注册账号和项目持有人分发的个人激活链接。

**默认记住当前设备，最长 30 天。** 免费实例重启、休眠或再次发布后清空云端账号与数据，独立体验区另有 1 小时闲置限制。请勿上传真实证件或使用常用密码。本机激活册不随仓库发布。

## v0.7 现场验收

[逐项核对、API、数据关系和部署步骤](docs/12-业务补齐与验收.md) ｜ [新增用例](test_dispatch.py) ｜ [外部账号配置](docs/06-账号与配置.md)

**附近应急**　选杭州西湖区、明天下午、日常保洁、应急，点击「呼叫附近人员」。同一浏览器退出顾客端，切换应急员工进入「应急大厅」。首位通过服务器复核的人获得订单，拒接按距离递补。平台可设同时邀请 1–6 人。无坐标时按档案距离，非道路里程。

![应急大厅](docs/dispatch.png)

**消息中心**　四端订单会话支持未读优先、文字、图片、草稿、增量刷新和已读回执。聊天图片不能充当履约证明。微信端有坐标时可调起地图，网页支持复制地址和外部路线链接。

![消息与未读会话](docs/inbox.png)

**视频审核**　测试脚本真实上传 [无声 MP4 样片](tests/playback.mp4)，由管理员在 Chrome 解码播放。微信模板及模拟控制器已测，仍需真机复验。

![管理员播放履约视频](docs/video-review.png)

**经营分析**　按城市、员工、服务日核对记账、退款、净收入和评分。已完成订单可登记线下收款流水。微信支付与退款只提供禁用状态的请求数据接口，未发生真实支付。

![机构与平台经营分析](docs/insights.png)

**本轮验证**　87 项自动测试通过。三人抢同一呼叫产生 1 单、2 次冲突。另有 [1,989 次本机回环请求](docs/soak-v7.json)通过校验。已提供私有员工 CSV 导入、可选容器配置、微信绑定后快捷登录和一次性状态提醒代码。Docker 未在本机启动，微信身份与通知仅做模拟。公共体验会重置，不用于正式收款或真实业务。

### 输入短词即可找服务

输入「厨房」可选除油、灶台清洁和收纳等项目。「冷气」会找到空调清洗，「空条清洗」也能识别。点击推荐直接沿用选定的城市、日期、时间和预算。

![厨房相关服务和应急报价](docs/fuzzy.png)

六轮离线训练使用 622 个派生样本。63 条定向样本首次命中 62 条，补词和纠正一条标签后命中 63 条。详见[评测程序](evaluate_search.py)和[样本限制](docs/11-四端激活与模糊检索.md)。v0.6 时共 77 项自动化测试通过。

## 产品与运行方式

微信顾客、员工、机构负责人共用一套原生小程序，平台人员使用 Web 管理后台。浏览器也提供三个业务角色的演示工作区。中文分类器、资格过滤、预约和收入记录在本机运行，无需在线 AI 密钥。

[快速启动](#快速启动) ｜ [账号与配置](docs/06-账号与配置.md) ｜ [需求](docs/01-需求规格.md) ｜ [产品 PRD](docs/02-PRD.md) ｜ [开发设计](docs/03-开发设计.md) ｜ [API 与 ER 图](docs/04-接口与数据.md) ｜ [部署和测试](docs/05-部署与验证.md) ｜ [范围核对](docs/07-四端验收矩阵.md)

## 从一句话到预约

在[在线顾客端](https://helin-home-services.onrender.com/customer)输入「上海徐汇区明天下午三点临时洗空调，预算三百元」。点击 **AI 解析**，核对区域、时间与服务，再打开人员详情。新演示库中此项基础价 149 元，应急加价 20 元，总价 169 元。也可以点「换个需求示例」，试试跨城市、长期周期、宠物或预算限制。

![跨城解析与报价](docs/cross-city.png)

**100 个开通城市 · 309 条区县选项 · 104 项服务 · 2,005 名员工**。数据为本地合成样例。用户可按分类和关键词找服务。机构按城市、技能或姓名找人，平台查价和管理账号。新目录随演示服务启动一次性追加，原有账号与订单保留。

![分类选择](docs/catalog.png)

[本轮验收报告及原始数据](docs/10-目录扩容与稳定性.md) · [目录与解析](market.py) · [离线评测与 JSONL 入口](benchmark.py) · [持续测试](soak.py)

## 统一登录，按身份进入独立工作区

[入口与权限、AI 评分、安全和性能对照报告](docs/09-身份安全与性能.md)

![统一登录](docs/login.png)

|注册|人员详情|
|---|---|
|![注册身份和邀请](docs/register.png)|![人员介绍与服务费用](docs/profile.png)|

客户、员工、机构负责人和管理员分别进入 /customer、/worker、/agency、/admin。后端校验身份与资源范围，工作台内不再提供角色切换。用户自行设定 6–128 位密码，可点眼睛查看或隐藏。允许纯数字，建议管理账号使用长随机密码。员工与管理人员使用一次性邀请激活。网页与原生微信小程序共用身份验证接口。

### 每位员工都有自己的排班日历和工资表

应急员工按服务日查看订单、休息和计件，长期员工还可查看出勤、加班和工资单。点击日期看当天明细，网页可导出 CSV。负责人按机构范围查看，平台可选所有员工。

![个人月历与计件表](docs/worker-month.png)

![排班与资质操作按钮](docs/worker-tools.png)

### 本机 HTTP 验证

以下为 v0.4 历史基线。v0.5 最终版在 8 线程、120.23 秒的本机持续测试中通过 4,046 次请求校验。见[最新报告](docs/10-目录扩容与稳定性.md)。

120 个合成订单，10 并发读取同一管理员视图，各版本 3 轮。新版 P95 为 112.47–143.75 ms，旧版为 693.55–1177.73 ms。新版每轮 50 个不同身份争同一档期，返回 1 次成功和 49 次预期冲突。见[逐轮数据与测量限制](docs/09-身份安全与性能.md)，不构成生产容量保证。

![禾邻家政网页端，解析一句话后筛选可约人员](docs/home.png)

## 本版重点

[业务规则、计算公式、接口和新增 ER 图](docs/08-排班薪资与退款.md) · [逐项验收与未验证边界](docs/07-四端验收矩阵.md)

### 多轮需求补充

先输入“下周二下午三点临时打扫卫生，两小时，预算两百元”，再输入“改到后天上午十点，有猫”，点「补充上一轮条件」。系统保留服务与预算，重算新时段及宠物条件下的候选人。

![保留预算并变更时间与宠物条件](docs/ai-dialogue.png)

### 长期排班与工资

选择管理后台或青禾负责人，打开「排班薪资」。点击日期登记出勤，工资试算显示标准分钟、实到、试用比例对应的基本工资和加班费。未完成考勤时不能封账。已发月份保留历史快照。

![长期员工月历及考勤](docs/roster.png)

![月薪试算](docs/salary.png)

### 佣金、结算与追收

在「分佣明细」查看订单费率快照和三方金额。示例订单 129 元，机构 12%、平台 5%，对应员工 107.07 元、机构 15.48 元、平台 6.45 元。工资和订单计件分别列账，需要在运营前确认薪酬制度。

![分佣和各方待结明细](docs/commission.png)

### 售后退款

后台「退款中心」含失败样例。点击成功回执可模拟重试。真实支付未启用。顾客可在订单详情查看退款流水、发起复议；平台也可裁决免费返工。

![失败退款与重试](docs/returns.png)

![退款与工单历史](docs/refund-history.png)

## 快速启动

Windows + Python 3.12。业务运行不需要第三方包。双击 **start.cmd** 后，打开 [统一登录](http://127.0.0.1:8795/)。也可使用 PowerShell：

```powershell
$env:DEMO_DB='helin-showcase-v4.db'
if (!(Test-Path $env:DEMO_DB)) { python fixture.py }
python demo_access.py
python server.py
```

**首次激活**　普通顾客可自行注册。体验已有数据请双击本机生成的 activate-local.html，选择样例身份并设置用户名、密码。每个邀请仅一次有效，24 小时过期。重新执行 python demo_access.py 会替换尚未使用的本机邀请。请保持同一 DEMO_DB 设置。此文件不随仓库或压缩包分发，不要转发。无默认密码。

1. 用顾客登录，输入“明天下午临时打扫卫生，至少三年经验”。查看详情，核对时间、经验、包含项目和总价后确认预约。
2. 退出并以对应员工账号登录，依次接单、到达、开工，上传[样例凭单](tests/sample.png)并提交完工。
3. 平台管理账号在材料审核中查看附件和通过。机构负责人在员工日历、分佣明细中核对。并行演示请用相互独立的浏览器配置文件。
4. 顾客提交售后。平台受理和裁决后查看退款中心和冲正记录。只模拟渠道回执，不转移真实资金。

## 微信小程序

导入 [mini](mini) 目录。三图由 WXML 编译结果、测试数据和 HTML 控件模拟生成，便于对照业务页面。实际设备字体、权限弹窗和导航效果需真机复核。

|顾客 · 需求解析|员工 · 履约|机构 · 排班|
|---|---|---|
|![顾客模板](docs/mini-customer.png)|![员工模板](docs/mini-worker.png)|![负责人模板](docs/mini-lead.png)|

## AI 选人与发单

[训练词组和推理](intelligence.py) → 可编辑表单 → [资格和时间校验](domain.py) → 候选排序 → 用户确认 → 事务内复查。模型只参与意图判断。单次预算、经验年限、宠物条件和工作日程影响候选。无达标人员时不自动放宽条件。匹配分是排序分值。

|移动网页|确认人选与费用|订单状态|
|---|---|---|
|![移动网页](docs/mobile.png)|![发单](docs/confirm.png)|![订单列表](docs/customer.png)|

## 员工与机构

员工可暂停接单、管理休息时段、提交资质和履约附件。长期人员需本人同意和平台开启互通才参与应急匹配。负责人只能查看本机构订单，处理排班、员工邀请和团队对账。

|员工工作台|材料提交|
|---|---|
|![员工工作台](docs/worker.png)|![上传](docs/evidence.png)|

![团队总览](docs/lead.png)

![团队员工管理](docs/team.png)

## 平台运营

总览支持按服务日、人员、城市和订单状态筛选。所有金额由服务器按分计算。待结算净额为账面净收入减争议冻结和已登记的线下结算金额。

![平台首页](docs/overview.png)

|订单跟踪|材料队列|
|---|---|
|![订单管理](docs/orders.png)|![材料审核](docs/review.png)|
|![查看完成凭单](docs/inspect.png)|![售后协调](docs/appeal.png)|

![收入与冲正](docs/finance.png)

|员工和资质|账号与机构|
|---|---|
|![资质](docs/staff.png)|![账号](docs/accounts.png)|
|![城市与价格](docs/cities.png)|![互通、时限与服务半径](docs/settings.png)|

![后台操作日志](docs/audit.png)

## 代码入口

|目录 / 文件|维护内容|
|---|---|
|[server.py](server.py)|HTTP 与独立工作区入口|
|[access.py](access.py)、[gateway.py](gateway.py)、[transport.py](transport.py)|身份、访问控制、快照和并发限制|
|[intelligence.py](intelligence.py)、[evaluate.py](evaluate.py)|字符特征、分类、字段提取、评分及合成回归集|
|[domain.py](domain.py)、[operations.py](operations.py)|预约、权限、状态机、材料、财务和管理操作|
|[schema.sql](schema.sql)、[backup.py](backup.py)|表、约束和可验证备份|
|[scheduling.py](scheduling.py)、[accounting.py](accounting.py)|合同排班、工资、分佣、模拟退款与结算|
|[extensions.py](extensions.py)、[attachments.py](attachments.py)、[test_extended.py](test_extended.py)|管理扩展、分片上传与新增回归|
|[web](web)、[mini](mini)|网页工作区与微信原生工程|
|[test_server.py](test_server.py)、[race.py](race.py)|单元、事务、权限与同档竞争|
|[browser.cjs](browser.cjs)、[mini-test.cjs](mini-test.cjs)、[compile-mini.cjs](compile-mini.cjs)、[mini-preview.cjs](mini-preview.cjs)|浏览器流程、模拟微信接口、模板编译和截图|

## v0.5 历史验收与边界

2026-12-15，75 项自动测试、20,800 组匹配、原有 100 条和新增 510 条离线合成回归样本、2/10/50 主体同档竞争、本地 Chrome 交易链、WXML/WXSS 编译、模拟微信控制器与 HTTP 联调已执行。测试条件、失败记录和复现步骤见 [验证手册](docs/05-部署与验证.md)。没有真机、支付渠道、公网压测、模型盲测或生产部署结论。

可在本地验证长期合同参数、跨日班次、月薪、机构分佣、模拟退款和附件初审。真实业务费率、考勤制度、地图路线、资质真伪、支付渠道、内容扫描和资料保留策略仍需确认。服务端当前为本机 SQLite 单写与 HTTP 标准库实现。私有部署上线前须完成认证加固、HTTPS、媒体与容量验证。

v0.7 [限量邀请与原子接单](https://github.com/mlt519666/engineering-playbook/blob/main/cases/bounded-offers.md)。v0.6 [公开体验与账号隔离经验](https://github.com/mlt519666/engineering-playbook/blob/main/cases/isolated-visitor.md)。v0.5 记录了[合成目录与分页验证](https://github.com/mlt519666/engineering-playbook/blob/79590bd3ea4c99e3eb213b57e0a54dbe7237e8b6/cases/directory-scale.md)。v0.4 记录了[HTTP 入口与字段权限复测](https://github.com/mlt519666/engineering-playbook/blob/822046d2d339574e97064d430c6a89315a16c6a7/cases/scoped-dashboard-http.md)。前版补充了[累计分配与回执重放案例](https://github.com/mlt519666/engineering-playbook/blob/9bcb08d81ea566dd651a4232d7e0658384835c5a/cases/monotone-allocation.md)。前版经验追溯见 [工程经验库的匿名案例](https://github.com/mlt519666/engineering-playbook/blob/1641b6081ae5406bd2a1af0203dd74b7162be2ff/cases/local-workflow-matrix.md)。仅抽取通用验证方法。项目仓库保持私有，未授予对外发布或宣传许可。
