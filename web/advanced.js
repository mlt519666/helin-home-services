let calendarMonth = '',
  selectedWorker = '',
  lastIntent = null
const parties = { worker: '员工', agency: '机构', platform: '平台' }
function extraPanel(rows) {
  const admin = kind === 'admin',
    manager = admin || kind === 'lead'
  const whos = data.staff.filter((w) => w.kind === '长期')
  const cards = (items) =>
    '<div class="metrics">' +
    items
      .map(
        ([k, v]) => '<button disabled><small>' + k + '</small><strong>' + v + '</strong></button>',
      )
      .join('') +
    '</div>'
  if (tab === '总览') {
    const days = {}
    for (const o of rows) {
      const d = new Date((o.created + 28800) * 1000).toISOString().slice(0, 10)
      days[d] = (days[d] || 0) + 1
    }
    return (
      '<h2>按创建日统计 · 最近有订单的 7 天</h2><article>' +
      Object.keys(days)
        .sort()
        .slice(-7)
        .map(
          (d) =>
            '<div class="bar">' +
            d +
            '<i><b style="width:' +
            (days[d] * 100) / Math.max(...Object.values(days)) +
            '%"></b></i>' +
            days[d] +
            ' 单</div>',
        )
        .join('') +
      '</article>'
    )
  }
  if (tab === '我的订单')
    return (
      '<h2>本地退款记录 · ' +
      money(sum(data.credits, 'cents')) +
      '</h2>' +
      table(
        ['流水', '退款金额', '时间'],
        data.credits.map((r) => [r.ref, money(r.cents), stamp(r.at)]),
      )
    )
  if (tab === '城市服务')
    return (
      '<h2>服务说明与费用</h2>' +
      table(
        ['服务', '包含', '应急加价', '优惠', ''],
        data.services
          .map((s, j) => {
            if (!s.name.includes(catalogSearch)) return null
            const x = data.catalog.find((r) => r.service === s.name) || {}
            return [
              s.name,
              esc(x.details || '按次上门服务'),
              money(x.urgent || 0),
              money(x.discount || 0),
              btn('编辑说明', 'xCatalog:' + j),
            ]
          })
          .filter(Boolean),
      )
    )
  if (['团队员工', '员工资质', '排班资质'].includes(tab))
    return (
      '<h2>服务范围与证明材料</h2>' +
      table(
        ['姓名', '区域', '凭证状态', '操作'],
        pageRows(data.staff).map((w) => [
          esc(w.name),
          esc(w.zone.areas || '全市'),
          w.proof.rev ? (w.proof.checkby ? '机构已审' : '待初审') : '仅文字',
          (w.proof.rev ? btn('查看凭证', 'xProof:' + w.id) : '') +
            (kind === 'lead' && w.proof.rev && !w.proof.checkby
              ? btn('初审通过', 'xCheck:' + w.id)
              : '') +
            (manager ? btn('服务范围', 'xZone:' + w.id) : '') +
            (admin ? btn('机构交接', 'xTransfer:' + w.id) : ''),
        ]),
      )
    )
  if (tab === '退款中心') {
    const refunds = rows.flatMap((o) => o.returns)
    return (
      cards([
        [
          '累计退款',
          money(
            sum(
              refunds.filter((r) => r.state === '已退款'),
              'amount',
            ),
          ),
        ],
        ['失败待重试', refunds.filter((r) => r.state === '失败待重试').length],
        ['待回执', refunds.filter((r) => r.state === '待回执').length],
        ['售后工单', rows.flatMap((o) => o.cases).length],
        ['返工任务', rows.filter((o) => o.rework.some((r) => r.child === o.id)).length],
      ]) +
      '<h2>退款回执 · 本地模拟渠道</h2>' +
      table(
        ['原单', '退款流水', '金额', '回执', '尝试', '操作'],
        refunds.map((r) => [
          r.oid,
          r.id,
          money(r.amount),
          tag(r.state),
          r.attempts,
          r.state === '已退款'
            ? btn('查看订单', 'order:' + r.oid)
            : btn('成功回执', 'xCallback:' + r.id + ':1', 'primary') +
              btn('失败回执', 'xCallback:' + r.id + ':0'),
        ]),
      ) +
      '<h2>争议与复议</h2>' +
      table(
        ['工单', '原单', '问题类型', '诉求', '结果', ''],
        rows.flatMap((o) =>
          o.cases.map((r) => [
            r.id,
            o.id,
            esc(r.category),
            esc(r.request),
            esc(r.decision || o.state),
            btn('详情', 'order:' + o.id),
          ]),
        ),
      )
    )
  }
  if (tab === '分佣明细') {
    const items = rows.filter((o) => o.ledger.length)
    const totals = (k) =>
      money(
        sum(
          items.map((o) => o.split),
          k,
        ),
      )
    return (
      cards([
        ['实收净额', totals('net')],
        ['员工计件', totals('worker')],
        ['机构佣金', totals('agency')],
        ['平台服务费', totals('platform')],
        [
          '待追收',
          money(
            items.reduce(
              (n, o) =>
                n + Object.keys(parties).reduce((s, k) => s + Math.max(0, -o.split[k + 'Due']), 0),
              0,
            ),
          ),
        ],
      ]) +
      '<div class="row"><h2>订单分佣 · 按发单费率</h2>' +
      btn('导出分佣', 'xCsv') +
      '</div>' +
      table(
        ['订单', '机构', '实收', '员工', '机构', '平台', '结算与追收'],
        items.map((o) => [
          btn('#' + o.id, 'order:' + o.id, 'link'),
          esc(o.team),
          money(o.split.net),
          money(o.split.worker),
          money(o.split.agency) + ' · ' + o.arrangement.agency / 100 + '%',
          money(o.split.platform) + ' · ' + o.arrangement.platform / 100 + '%',
          ['售后中', '处理中', '退款中'].includes(o.state)
            ? tag('冻结')
            : Object.keys(parties)
                .map((k) => {
                  const v = o.split[k + 'Due']
                  return !v
                    ? ''
                    : admin
                      ? btn(
                          parties[k] + (v < 0 ? '追收' : '待结') + money(Math.abs(v)),
                          'xSettle:' + o.id + ':' + k,
                        )
                      : tag(parties[k] + money(v))
                })
                .join('') || tag('已结清'),
        ]),
      ) +
      '<h2>新订单费率</h2>' +
      table(
        ['机构', '机构佣金', '平台服务费', '员工计件', '操作'],
        [...new Set(data.staff.map((w) => w.team))].map((t, j) => {
          const p = data.policy.find((r) => r.team === t) || { agency: 0, platform: 0 }
          return [
            esc(t),
            p.agency / 100 + '%',
            p.platform / 100 + '%',
            (10000 - p.agency - p.platform) / 100 + '%',
            admin ? btn('调整费率', 'xPolicy:' + j) : '由平台维护',
          ]
        }),
      )
    )
  }
  if (tab === '排班薪资') {
    if (!whos.length) return '<article>目前没有长期员工，计件收入请查看收入对账。</article>'
    const w = whos.find((r) => r.id === +selectedWorker) || whos[0],
      p = w.contract
    const m = calendarMonth || p.first?.slice(0, 7) || data.today.slice(0, 7)
    const list = w.shifts.filter((x) => x.start.startsWith(m)),
      paid = w.payroll.find((x) => x.month === m)

    const controls =
      '<div class="filters roster">' +
      select(
        'person',
        '长期员工',
        whos.map((r) => [r.id, r.name]),
        w.id,
      ) +
      input('month', '考勤月', m, 'month') +
      (manager ? btn('合同与排班', 'xPlan:' + w.id, 'primary') : '') +
      (list.length ? btn('工资试算', 'xPreview:' + w.id + ':' + m) : '') +
      '</div>'
    if (!p.first)
      return controls + '<article>尚未建立长期合同，请由负责人或平台设置月薪和工作日。</article>'
    const days = Array.from(
      { length: new Date(+m.slice(0, 4), +m.slice(5), 0).getDate() },
      (_, j) => {
        const dt = m + '-' + String(j + 1).padStart(2, '0')
        const x = list.find((r) => r.start.startsWith(dt))
        return (
          '<button class="shift ' +
          (x ? 'scheduled' : '') +
          '" ' +
          (x && manager ? 'data-cmd="xAttendance:' + w.id + ':' + x.id + '"' : 'disabled') +
          '><strong>' +
          (j + 1) +
          '</strong><small>' +
          (x
            ? x.start.slice(11) +
              '–' +
              x.finish.slice(11) +
              (x.start.slice(0, 10) !== x.finish.slice(0, 10) ? ' +1' : '')
            : '休') +
          '</small>' +
          (x ? tag(x.status) : '') +
          '</button>'
        )
      },
    ).join('')
    return (
      controls +
      '<article><div class="row">' +
      person(w) +
      '<div>' +
      esc(p.first) +
      ' 至 ' +
      esc(p.last) +
      '<br>月薪 ' +
      money(p.salary) +
      ' · 试用 ' +
      p.trial +
      ' 天 · 加班 ' +
      money(p.overtime) +
      '/小时</div></div></article>' +
      cards([
        ['计划班次', list.length],
        ['已出勤', list.filter((r) => r.status === '出勤').length],
        ['出勤小时', +(sum(list, 'actual') / 60).toFixed(2)],
        ['加班小时', +(sum(list, 'extra') / 60).toFixed(2)],
        ['工资单', paid ? money(paid.total) : '待试算'],
      ]) +
      '<div class="row"><h2>' +
      m +
      ' 考勤</h2><small>按开班日归属 · +1 表示次日结束</small></div><div class="calendar">' +
      [...'一二三四五六日'].map((v) => '<b>周' + v + '</b>').join('') +
      '<i style="display:contents">' +
      '</i>'.repeat(1) +
      '<span></span>'.repeat((new Date(m + '-01T12:00').getDay() + 6) % 7) +
      days +
      '</div>' +
      '<h2>月度工资单</h2>' +
      table(
        ['月份', '基本工资', '加班费', '合计', '状态', '操作'],
        w.payroll.map((x) => {
          const r = JSON.parse(x.detail)
          return [
            x.month,
            money(r.base),
            money(r.allowance),
            money(x.total),
            tag(x.state),
            btn('详情', 'xPreview:' + w.id + ':' + x.month) +
              (admin && x.state !== '已发放'
                ? btn(
                    x.state === '草稿' ? '确认封账' : '登记发放',
                    'xWage:' + w.id + ':' + x.month,
                    'primary',
                  )
                : ''),
          ]
        }),
      )
    )
  }
  return ''
}
function extraDetails(o) {
  const t = o.arrangement
  return (
    '<p><small>' +
    esc(t.starts.replace('T', ' ')) +
    ' 至 ' +
    esc(t.ends.replace('T', ' ')) +
    '<br>基础费 ' +
    money(t.base) +
    ' · 加急 ' +
    money(t.extra) +
    ' · 优惠 ' +
    money(t.discount) +
    '</small></p>' +
    o.cases
      .map(
        (x) =>
          '<p>工单 #' +
          x.id +
          ' · ' +
          esc(x.category) +
          '<br>' +
          esc(x.request) +
          ' · ' +
          esc(x.decision || '待裁决') +
          ' ' +
          esc(x.reason) +
          '</p>',
      )
      .join('') +
    o.returns
      .map((r) => '<p>' + r.id + ' · ' + money(r.amount) + ' · ' + r.state + '</p>')
      .join('') +
    o.rework
      .map((r) => btn('关联订单', 'order:' + (o.id === r.parent ? r.child : r.parent)))
      .join('')
  )
}
function disputeFields(op) {
  if (['申诉', '复议'].includes(op))
    return (
      select('category', '问题类型', ['服务质量', '迟到', '费用争议', '其他']) +
      input('request', '诉求', '协商处理')
    )
  if (op === '办结')
    return (
      select('decision', '裁决', ['按金额', '部分退款', '全额退款', '驳回', '返工']) +
      input('refund', '部分退款金额（元）', 0, 'number', 'step=".01"') +
      select('channel', '本地模拟渠道', ['自动成功', '模拟失败', '待回执']) +
      input('day', '返工日期', data.tomorrow, 'date') +
      select('period', '返工时段', periods)
    )
  return ''
}
async function advanced(a, id, arg) {
  const w = data.staff.find((w) => w.id === +id),
    o = data.orders.find((o) => o.id === +id)
  if (a === 'xDraft') {
    await api('draft', { id: o.id, rev: o.rev, body: fields().body })
    $('.error').textContent = '草稿已保存'
    return
  }
  if (a === 'xCsv') {
    const rows = [
      [
        '订单',
        '机构',
        '实收分',
        '员工分',
        '机构分',
        '平台分',
        '员工待结分',
        '机构待结分',
        '平台待结分',
      ],
      ...filtered()
        .filter((o) => o.ledger.length)
        .map((o) => [
          o.id,
          o.team,
          ...['net', 'worker', 'agency', 'platform', 'workerDue', 'agencyDue', 'platformDue'].map(
            (k) => o.split[k],
          ),
        ]),
    ]
    const link = document.createElement('a')
    link.href = URL.createObjectURL(
      new Blob([
        '\ufeff' +
          rows
            .map((r) =>
              r
                .map(
                  (v) =>
                    '"' +
                    String(v)
                      .replace(/^[=+@-]/, "'$&")
                      .replaceAll('"', '""') +
                    '"',
                )
                .join(','),
            )
            .join('\r\n'),
      ]),
    )
    link.download = '分佣明细.csv'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
    return
  }
  if (a === 'xPolicy') {
    const team = [...new Set(data.staff.map((w) => w.team))][+id],
      p = data.policy.find((x) => x.team === team)
    return confirmAction(
      team + ' · 仅影响新订单',
      'policy',
      { team },
      input('agency', '机构费率（基点，100 = 1%）', p?.agency || 0, 'number') +
        input('platform', '平台费率（基点）', p?.platform || 0, 'number'),
    )
  }
  if (a === 'xSettle')
    return confirmAction(
      '登记线下' +
        parties[arg] +
        (o.split[arg + 'Due'] < 0 ? '追收' : '结算') +
        ' ' +
        money(Math.abs(o.split[arg + 'Due'])),
      'settle',
      { id: o.id, party: arg, amount: o.split[arg + 'Due'], rev: o.split[arg + 'Rev'] },
    )
  if (a === 'xCallback') {
    const r = data.orders.flatMap((o) => o.returns).find((r) => r.id === id)
    return confirmAction('模拟渠道回执 ' + money(r.amount), 'callback', {
      ref: id,
      amount: r.amount,
      ok: +arg,
    })
  }
  if (a === 'xCatalog') {
    const service = data.services[+id].name,
      c = data.catalog.find((x) => x.service === service) || {}
    return confirmAction(
      service,
      'catalog',
      { service },
      input('details', '服务内容', c.details) +
        input('excluded', '不包含', c.excluded) +
        input('urgent', '应急加价（分）', c.urgent || 0, 'number') +
        input('discount', '优惠（分）', c.discount || 0, 'number'),
    )
  }
  if (a === 'xTransfer')
    return confirmAction(
      '机构交接 · 历史订单留原机构',
      'transfer',
      { worker: w.id },
      input('team', '新机构'),
    )
  if (a === 'xZone')
    return confirmAction(
      '服务范围',
      'zone',
      { worker: w.id },
      input('areas', '区域，英文逗号分隔，空白不限', w.zone.areas) +
        input('lat', '出发点纬度', w.zone.lat) +
        input('lng', '出发点经度', w.zone.lng),
    )
  if (a === 'xProof') {
    const r = await api('proof', { worker: w.id })
    return modal(
      '资质材料',
      '<img style="width:100%" src="data:' + r.mime + ';base64,' + r.base64 + '">',
    )
  }
  if (a === 'xCheck')
    return confirmAction('已核对资质附件', 'precheck', { worker: w.id, rev: w.rev })
  if (a === 'xPlan') {
    const p = w.contract
    return confirmAction(
      w.name + ' · 长期合同',
      'plan',
      { worker: w.id, rev: p.rev || 0 },
      '<div class="gridform">' +
        input('first', '开始日期', p.first || data.today, 'date') +
        input('last', '结束日期', p.last || data.tomorrow, 'date') +
        input('week', '工作日 1–7', p.week || '12345') +
        input('salary', '月薪（分）', p.salary || 600000, 'number') +
        input('starts', '上班', p.starts || '09:00', 'time') +
        input('ends', '下班（可跨天）', p.ends || '18:00', 'time') +
        input('trial', '试用天数', p.trial || 0, 'number') +
        input('trialRate', '试用工资比例 %', p.trialRate ?? 100, 'number') +
        input('overtime', '加班时薪（分）', p.overtime || 3000, 'number') +
        '</div>',
    )
  }
  if (a === 'xAttendance') {
    const r = w.shifts.find((x) => x.id === +arg)
    return confirmAction(
      w.name + ' · ' + r.start.slice(0, 10),
      'attendance',
      { id: r.id, rev: r.rev },
      select(
        'status',
        '考勤',
        ['出勤', '请假', '缺勤', '排班'],
        r.status === '排班' ? '出勤' : r.status,
      ) +
        input(
          'actual',
          '出勤分钟',
          r.actual || (Date.parse(r.finish) - Date.parse(r.start)) / 60000,
          'number',
        ) +
        input('extra', '额外加班分钟', r.extra, 'number') +
        input('note', '说明', r.note),
    )
  }
  const pay = w.payroll.find((x) => x.month === arg)
  if (a === 'xPreview') {
    const x = await api('preview', { worker: w.id, month: arg })
    const text =
      '<p>标准 ' +
      x.standard +
      ' 分钟 · 出勤 ' +
      x.actual +
      ' 分钟 · 加班 ' +
      x.extra +
      ' 分钟</p><p>待登记 ' +
      x.pending +
      ' 班 · 基本工资 ' +
      money(x.base) +
      ' · 加班 ' +
      money(x.allowance) +
      '</p><h2>应计 ' +
      money(x.total) +
      '</h2><small>工资与订单计件独立列示，未计算税费。</small>'
    if (!pay && kind !== 'worker')
      return confirmAction(
        w.name + ' · 生成工资草稿',
        'wages',
        { worker: w.id, month: arg, state: '草稿', rev: 0 },
        text,
      )
    return modal(w.name + ' · ' + arg, text)
  }
  if (a === 'xWage')
    return confirmAction(
      (pay.state === '草稿' ? '确认工资' : '登记已线下发放') + money(pay.total),
      'wages',
      { worker: w.id, month: arg, state: pay.state === '草稿' ? '已确认' : '已发放', rev: pay.rev },
    )
}
