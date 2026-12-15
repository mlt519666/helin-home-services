# 禾邻家政 · 本地联调版 v0.3

微信顾客、员工、机构负责人共用一套原生小程序，平台人员使用 Web 管理后台。浏览器也提供三个业务角色的演示工作区。中文分类器、资格过滤、预约和收入记录在本机运行，无需在线 AI 密钥。

[快速启动](#快速启动) ｜ [账号与配置](docs/06-账号与配置.md) ｜ [需求](docs/01-需求规格.md) ｜ [产品 PRD](docs/02-PRD.md) ｜ [开发设计](docs/03-开发设计.md) ｜ [API 与 ER 图](docs/04-接口与数据.md) ｜ [部署和测试](docs/05-部署与验证.md) ｜ [范围核对](docs/07-四端验收矩阵.md)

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

Python 3.12，业务运行只使用标准库。Windows 可双击 **start.cmd**。想直接查看有样例订单的后台，可在项目根目录的 PowerShell 使用以下命令。

```powershell
$env:DEMO_DB='helin-showcase-v3.db'
if (!(Test-Path $env:DEMO_DB)) { python fixture.py }
python server.py
```

打开 [本机演示](http://127.0.0.1:8785/)，右上角切换角色。直接运行 python server.py 使用 helin-v3.db，初始有示例人员，无订单。fixture.py 只向新文件写入虚构样例，已有文件会拒绝覆盖。**演示模式允许任意切换角色，不得使用真实资料或公开端口。** 非演示模式使用独立数据文件和密钥登录。

1. 顾客输入“明天下午临时打扫卫生，至少三年经验”，点击 AI 解析，选择林晓梅并确认预约。
2. 切换林晓梅，订单管理中依次接单、到达、开工。打开详情上传 [示例完工单](tests/sample.png)，填写说明提交完工。
3. 管理后台进入材料审核，预览文件后通过。切换青禾负责人，在团队和收入界面核对。
4. 顾客可对已完成订单申诉。平台受理后填写裁决和冲正金额，办结后检查收入对账。系统只记账，未连接支付或银行网络。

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
|[server.py](server.py)|HTTP、微信登录适配、令牌签发与校验|
|[intelligence.py](intelligence.py)、[evaluate.py](evaluate.py)|字符特征、分类、字段提取、评分及合成回归集|
|[domain.py](domain.py)、[operations.py](operations.py)|预约、权限、状态机、材料、财务和管理操作|
|[schema.sql](schema.sql)、[backup.py](backup.py)|表、约束和可验证备份|
|[scheduling.py](scheduling.py)、[accounting.py](accounting.py)|合同排班、工资、分佣、模拟退款与结算|
|[extensions.py](extensions.py)、[attachments.py](attachments.py)、[test_extended.py](test_extended.py)|管理扩展、分片上传与新增回归|
|[web](web)、[mini](mini)|网页工作区与微信原生工程|
|[test_server.py](test_server.py)、[race.py](race.py)|单元、事务、权限与同档竞争|
|[browser.cjs](browser.cjs)、[mini-test.cjs](mini-test.cjs)、[compile-mini.cjs](compile-mini.cjs)、[mini-preview.cjs](mini-preview.cjs)|浏览器流程、模拟微信接口、模板编译和截图|

## 验收与边界

2026-12-15，53 项自动测试、100 条合成回归样本、2/10/50 主体同档竞争、本地 Chrome 交易链、WXML/WXSS 编译、模拟微信控制器与 HTTP 联调已执行。测试条件、失败记录和复现步骤见 [验证手册](docs/05-部署与验证.md)。没有真机、支付渠道、公网压测、模型盲测或生产部署结论。

可在本地验证长期合同参数、跨日班次、月薪、机构分佣、模拟退款和附件初审。真实业务费率、考勤制度、地图路线、资质真伪、支付渠道、内容扫描和资料保留策略仍需确认。服务端当前为本机 SQLite 单写与 HTTP 标准库实现。私有部署上线前须完成认证加固、HTTPS、媒体与容量验证。

本次补充了[累计分配与回执重放案例](https://github.com/mlt519666/engineering-playbook/blob/9bcb08d81ea566dd651a4232d7e0658384835c5a/cases/monotone-allocation.md)。前版经验追溯见 [工程经验库的匿名案例](https://github.com/mlt519666/engineering-playbook/blob/1641b6081ae5406bd2a1af0203dd74b7162be2ff/cases/local-workflow-matrix.md)。仅抽取通用验证方法。项目仓库保持私有，未授予对外发布或宣传许可。
