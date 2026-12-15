const routes = { user: '/customer', worker: '/worker', lead: '/agency', admin: '/admin' }
const portals = { user: '顾客中心', worker: '员工工作台', lead: '机构工作台', admin: '管理后台' }
function showIdentity() {
  if (routes[kind] !== location.pathname) {
    main.replaceChildren()
    location.replace('/')
    throw Error('身份变化，请重新登录')
  }
  document.body.dataset.portal = kind
  document.title = portals[kind] + ' · 禾邻'
  $('#identity').textContent = portals[kind] + ' / ' + data.me.name
  $('footer').textContent = config.demo
    ? '禾邻家政 · 体验数据，请勿填写真实资料'
    : '禾邻家政 · 私有工作区'
}
function profile(x) {
  const line = (k, v, cls = '') =>
    '<div class="fact ' + cls + '"><dt>' + k + '：</dt><dd>' + esc(v) + '</dd></div>'
  const time = x.windows
    .map(
      ([a, b]) =>
        a.replace('T', ' ') +
        ' 至 ' +
        (a.slice(0, 10) === b.slice(0, 10) ? b.slice(11) : b.replace('T', ' ')),
    )
    .join('\n')
  const total = money(x.fee * x.times.length)
  const skills = x.skills.split(',').filter((s) => s !== form.service)
  const hints = [
    x.times.length + ' 个档期可约',
    form.years ? '满足 ' + form.years + ' 年经验要求' : '技能符合',
    form.pet ? '可接宠物家庭' : '',
    form.budget ? '预算内' : '',
  ].filter(Boolean)
  return `<div class="dossier">
    <div class="portrait">${face(x)}<div><strong>${esc(x.name)}</strong>${tag('已认证')}<small>${esc(x.team)} · ${esc(x.kind)}员工</small></div>
    <div class="rank"><small>匹配分</small><strong>${x.score}</strong></div></div>
    <div class="highlights"><div>从业经验<b>${x.years} 年</b></div><div>服务评分<b>${x.rating ? '★ ' + x.rating.toFixed(2) : '暂无'}</b></div><div>服务距离<b>${x.km} km</b></div></div>
    <div class="offer"><div><strong>${esc(form.service)}</strong><small>${esc(form.city + ' · ' + form.area + ' · ' + form.mode)}</small></div><div>费用合计<b>${total}</b></div></div>
    <div class="fits">${hints.map((h) => tag('✓ ' + h)).join('')}</div>
    <dl>${line('服务时间', time, 'wide times emph') + line('服务内容', x.details, 'wide') + line('不含项目', x.excluded, 'wide')}</dl>
    <details><summary>更多专长与匹配依据</summary><dl>${(skills.length ? line('其他专长', skills.join('、'), 'wide') : '') + line('评分来源', x.reviews ? x.reviews + ' 笔同类评价' : config.demo ? '演示档案' : '暂无评价', 'wide') + line('距离来源', x.distanceSource, 'wide') + line('匹配依据', x.reason, 'wide')}</dl></details>
    <details><summary>费用明细 · ${money(x.fee)} × ${x.times.length} 次</summary><dl>${line('基础单价', money(x.base)) + line('每次加急', money(x.extra)) + line('每次优惠', money(x.discount)) + line('取消规则', '接单前免费取消', 'wide')}</dl></details>
  </div>`
}
let workerPick = '',
  monthPick = '',
  dayPick = ''
function calendarPanel() {
  const w = data.staff.find((x) => x.id === +workerPick) || data.staff[0]
  if (!w) return '<article>暂无可查看的员工</article>'
  const m = monthPick || data.today.slice(0, 7)
  const orders = data.orders.filter((o) => o.worker === w.id && o.arrangement.starts.startsWith(m))
  const shifts = w.shifts.filter((r) => r.start.startsWith(m)),
    pay = w.payroll.find((r) => r.month === m)
  const active = orders.filter((o) => !['已取消', '已拒单', '已超时'].includes(o.state))
  const dayList = dayPick ? orders.filter((o) => o.arrangement.starts.startsWith(dayPick)) : orders
  const dow = (new Date(m + '-01T12:00').getDay() + 6) % 7
  const cells = Array.from(
    { length: new Date(+m.slice(0, 4), +m.slice(5), 0).getDate() },
    (_, i) => {
      const d = m + '-' + String(i + 1).padStart(2, '0')
      const scheduled = shifts.find((r) => r.start.startsWith(d))
      const rest = w.rest
        .filter((t) => t.startsWith(d))
        .map((t) => t.slice(10))
        .join('、')
      const jobs = active.filter((o) => o.arrangement.starts.startsWith(d)),
        earn = sum(jobs, 'cents')
      return (
        '<button class="personalDay ' +
        (jobs.length ? 'filled ' : '') +
        (dayPick === d ? 'picked ' : '') +
        (d === data.today ? 'today' : '') +
        '" data-cmd="day:' +
        d +
        '"><b>' +
        (i + 1) +
        '</b><small>' +
        esc(
          scheduled
            ? scheduled.start.slice(11) + '–' + scheduled.finish.slice(11)
            : rest
              ? rest + '休息'
              : jobs.length
                ? jobs.length + ' 单'
                : '',
        ) +
        '</small><strong>' +
        esc(earn ? money(earn) : jobs.length ? jobs[0].state : scheduled?.status || '') +
        '</strong></button>'
      )
    },
  ).join('')
  const summary = [
    ['已排服务', active.length + ' 单'],
    ['计件收入', money(sum(orders, 'cents'))],
    ['售后冻结', money(sum(orders, 'frozen'))],
    ['计件待结', money(sum(orders, 'cents') - sum(orders, 'paid') - sum(orders, 'frozen'))],
    ['月薪单', pay ? money(pay.total) : w.kind === '应急' ? '按单计费' : '待核算'],
  ]
  const bars = summary
    .map(([k, v]) => '<button disabled><small>' + k + '</small><strong>' + v + '</strong></button>')
    .join('')
  return (
    '<div class="filters workerFilter">' +
    select(
      'staffId',
      '员工',
      data.staff.map((s) => [s.id, s.name + ' · ' + s.kind]),
      w.id,
    ) +
    input('payPeriod', '服务月份', m, 'month') +
    btn('本月', 'monthNow') +
    btn('导出工资表', 'payCsv') +
    '</div><div class="metrics">' +
    bars +
    '</div><article class="personal"><div class="row"><h3>' +
    esc(w.name) +
    ' · 排班日历</h3><small>选择日期查看明细　' +
    btn('整月', 'day:', 'link') +
    '</small></div><div class="calendar">' +
    [...'一二三四五六日'].map((d) => '<b>周' + d + '</b>').join('') +
    '<span></span>'.repeat(dow) +
    cells +
    '</div></article>' +
    '<h2>工资表 · ' +
    esc(dayPick || m) +
    '</h2><p class="muted">按服务开始日归属。计件与月薪分别列账，负数表示待追收。</p>' +
    table(
      ['订单', '服务时间', '项目', '状态', '员工计件', '冻结', '已登记', '待结'],
      dayList.map((o) => [
        btn('#' + o.id, 'order:' + o.id, 'link'),
        o.arrangement.starts.replace('T', ' '),
        o.service,
        tag(o.state),
        money(o.cents),
        money(o.frozen),
        money(o.paid),
        money(o.cents - o.paid - o.frozen),
      ]),
    ) +
    (pay
      ? '<h2>月薪明细</h2>' +
        table(['月份', '出勤分钟', '基本工资', '加班费', '应计', '状态'], [payRow(pay)])
      : '')
  )
}
function payRow(p) {
  const x = JSON.parse(p.detail)
  return [p.month, x.actual, money(x.base), money(x.allowance), money(p.total), p.state]
}
function downloadPay() {
  const w = data.staff.find((x) => x.id === +workerPick) || data.staff[0],
    m = monthPick || data.today.slice(0, 7)
  const rows = [
    ['订单', '日期', '项目', '收入分', '冻结分', '已结分', '待结分'],
    ...data.orders
      .filter((o) => o.worker === w.id && o.arrangement.starts.startsWith(dayPick || m))
      .map((o) => [
        o.id,
        o.arrangement.starts,
        o.service,
        o.cents,
        o.frozen,
        o.paid,
        o.cents - o.paid - o.frozen,
      ]),
    ['月份', '出勤分钟', '基本工资', '加班费', '月薪应计', '状态'],
    ...w.payroll.filter((p) => p.month === m).map(payRow),
  ]
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map((r) => r.join(',')).join('\r\n')]))
  a.download = m + '-工资明细.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

function inbox(rows) {
  const last = (o) => o.msgs.at(-1)
  const sorted = rows
    .filter(last)
    .sort((a, b) => Number(!!b.unread) - Number(!!a.unread) || last(b).id - last(a).id)
  return (
    '<article><h3>' +
    sum(sorted, 'unread') +
    ' 条未读 · ' +
    sorted.length +
    ' 个订单会话</h3>' +
    (sorted
      .map(
        (o) =>
          `<button class="conversation" data-cmd="order:${o.id}">${face({ id: o.worker })}<span><b>#${o.id}　${esc(o.service)} · ${esc(o.name)}</b><small>${esc(last(o).sender)}　${esc(last(o).body)}</small></span><span><small>${stamp(last(o).at)}</small>${o.unread ? tag(o.unread + ' 未读') : tag('已读')}</span></button>`,
      )
      .join('') || '暂无会话') +
    '</article>'
  )
}
function rushPanel() {
  return (
    '<p>按距离依次邀请，详细地址仅在接单后提供给员工。无坐标时按档案距离排序。</p><div class="tiles">' +
    (data.calls
      .map((r) => {
        const live = r.state === '呼叫中' && r.deadline > Date.now() / 1000
        return `<article><div class="row"><h3>${esc(r.service)} · ${money(r.fee)}</h3>${tag('呼叫 #' + r.id)}</div><p>${esc(r.city + r.area)}　${esc(r.day + r.period + ' ' + r.start)} · ${r.minutes} 分钟</p>${live ? `<div data-end="${r.deadline}"><strong>等待响应</strong> · 已邀请 ${r.count} 人<div class="row">${kind === 'worker' ? btn('立即抢单', 'claim:' + r.id, 'primary') + btn('不接此单', 'decline:' + r.id) : kind === 'user' ? btn('撤回呼叫', 'withdraw:' + r.id) : ''}</div></div>` : tag(r.state === '呼叫中' ? '已超时' : r.state) + (r.oid ? btn('订单 #' + r.oid, 'order:' + r.oid, 'link') : '')}</article>`
      })
      .join('') || '<article>暂无呼叫</article>') +
    '</div>'
  )
}
setInterval(
  () =>
    document.querySelectorAll('[data-end]').forEach((el) => {
      const left = Math.ceil(+el.dataset.end - Date.now() / 1000)
      if (left <= 0) {
        el.textContent = '呼叫结束，请刷新查看结果'
        return
      }
      el.querySelector('strong').textContent = '剩余 ' + left + ' 秒'
    }),
  500,
)
function insights(rows) {
  const group = (key) => {
    const by = new Map()
    for (const o of rows) {
      const k = key(o)
      if (!by.has(k)) by.set(k, [])
      by.get(k).push(o)
    }
    return table(
      ['维度', '订单', '已记账', '完成率', '退款', '净收入', '评分'],
      [...by]
        .sort((a, b) =>
          /^\d{4}-/.test(a[0]) ? b[0].localeCompare(a[0]) : b[1].length - a[1].length,
        )
        .map(([k, g]) => {
          const booked = g.filter((o) => o.ledger.some((l) => l.kind === '收入')),
            refunds = g.flatMap((o) => o.returns).filter((x) => x.state === '已退款'),
            stars = g.filter((o) => o.rating?.stars)
          return [
            esc(k),
            g.length,
            booked.length,
            Math.round((booked.length * 100) / g.length) + '%',
            money(sum(refunds, 'amount')),
            money(sum(g, 'cents')),
            stars.length
              ? (
                  sum(
                    stars.map((o) => o.rating),
                    'stars',
                  ) / stars.length
                ).toFixed(2)
              : '—',
          ]
        }),
    )
  }
  return (
    '<p>按当前筛选统计。完成率为已审核记账订单占全部订单的比例，净收入已扣退款。</p><h3>城市比较</h3>' +
    group((o) => o.city) +
    '<h3>员工履约</h3>' +
    group((o) => o.name + ' #' + o.worker) +
    '<h3>服务日收入趋势</h3>' +
    group((o) => o.slot.slice(0, 10))
  )
}
