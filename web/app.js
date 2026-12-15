function eye(field) {
  const button = document.createElement('button')
  button.type = 'button'
  button.className = 'eye'
  button.innerHTML =
    '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M2 12 Q12 -3 22 12 Q12 27 2 12Z"/><circle cx="12" cy="12" r="3"/><path class="slash" d="M3 3L21 21"/></svg>'
  function toggle(open) {
    field.type = open ? 'text' : 'password'
    button.title = open ? '隐藏密码' : '显示密码'
    button.setAttribute('aria-label', button.title)
    button.setAttribute('aria-pressed', String(open))
  }
  button.onclick = () => toggle(field.type === 'password')
  field.after(button)
  toggle(false)
  return toggle
}
function face(w) {
  const c = ['', '#b9e0d2', '#f6dfb7', '#c8def3', '#ddd2f1', '#f2cfbd'][((w.id - 1) % 5) + 1]
  const shirt = ['', '#238873', '#d78352', '#416f9b', '#8163a5', '#b95545'][((w.id - 1) % 5) + 1]
  return `<svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="40" r="40" fill="${c}"/><g fill="#43322c"><circle cx="40" cy="34" r="23"/><circle cx="${w.id % 2 ? 44 : 26}" cy="17" r="12"/></g><path fill="${shirt}" d="M8 82Q12 55 40 55Q68 55 72 82"/><path fill="white" d="M27 56L40 74L53 56"/><path fill="#ffcca2" d="M35 49V60Q40 67 45 60V49"/><ellipse cx="40" cy="36" rx="17" ry="20" fill="#ffdbb7"/><path fill="#43322c" d="M21 33Q${w.id % 2 ? 38 : 25} 32 43 19Q52 31 60 32Q57 11 40 12Q21 12 21 33"/><circle cx="33" cy="36" r="1.6"/><circle cx="47" cy="36" r="1.6"/><path stroke="#b06151" fill="none" stroke-width="2" d="M35 44Q40 49 45 44"/></svg>`
}
function person(w) {
  return `<div class="person">${face(w)}<div><h3>${esc(w.name)} <span class="tag">${w.verified ? '✓ 已认证' : '待审核'}</span></h3><small><b class="star">★ ${w.rating.toFixed(2)}</b>　${w.years} 年经验　${w.km} km</small></div></div>`
}
const icons = [
  'M20 3L12 13L17 18L5 22L2 19L8 10L13 14M7 16L4 20M20 12V18M17 15H23',
  'M7 3H15V6H7ZM9 6V10L5 14V22H18V14L13 10V6M6 16H17M20 5V11M17 8H23',
  'M3 6H21V21H3ZM2 3H22V7H2ZM9 11H15',
  'M3 12H21L19 20H5ZM1 12H23M4 9Q12 1 20 9ZM12 5V3',
]

const $ = (s) => document.querySelector(s),
  main = $('main'),
  dialog = $('dialog')
const esc = (v) =>
  String(v ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('"', '&quot;')
const money = (c) => '¥' + (c / 100).toFixed(2).replace(/\.00$/, '')
const stamp = (t) => new Date(t * 1000).toLocaleString('zh-CN', { hour12: false })
const btn = (title, cmd, cls = 'soft') =>
  `<button type="button" class="${cls}" data-cmd="${cmd}">${esc(title)}</button>`
const tag = (x) => `<span class="tag">${esc(x)}</span>`
const input = (name, label, value = '', type = 'text', extra = '') =>
  `<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" ${extra}></label>`
const select = (name, label, opts, value) =>
  `<label>${label}<select name="${name}">${opts
    .map((o) => {
      const [v, l] = Array.isArray(o) ? o : [o, o]
      return `<option value="${esc(v)}" ${String(value) == String(v) ? 'selected' : ''}>${esc(l)}</option>`
    })
    .join('')}</select></label>`
const sum = (rows, key) => rows.reduce((v, o) => v + o[key], 0)
const cols = (arr) => arr.map((x) => '<th>' + x + '</th>').join('')
const table = (heads, rows) =>
  `<div class="scroll"><table><thead><tr>${cols(heads)}</tr></thead><tbody>${rows.map((row) => '<tr>' + row.map((v) => '<td>' + v + '</td>').join('') + '</tr>').join('')}</tbody></table>${rows.length ? '' : '<p class="empty">暂无记录</p>'}</div>`
const periods = ['上午', '下午', '晚上'],
  names = { user: '顾客', admin: '管理后台', lead: '团队', worker: '员工' }
let data,
  config,
  kind,
  tab,
  people = [],
  filter = {},
  epoch = 0,
  busy = false,
  timer,
  query = '明天下午临时打扫卫生，至少三年经验',
  form,
  info = '',
  pending,
  urls = []
const toast = (t) => {
  clearTimeout(timer)
  $('#toast').textContent = t
  $('#toast').hidden = false
  timer = setTimeout(() => ($('#toast').hidden = true), 3200)
}
async function api(op, d = {}) {
  const r = await fetch('/api/' + encodeURIComponent(op), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Helin-Web': '1',
      'X-Helin-Actor': data?.me.id || '',
    },
    body: JSON.stringify(d),
  })
  if (r.status === 401) {
    main.replaceChildren()
    dialog.close()

    location.replace('/')
  }
  if (['file', 'chatFile'].includes(op) && r.ok) return r.blob()
  const x = await r.json()
  if (!r.ok) throw Error(x.error)
  return x
}
function modal(title, body, cmd = '', label = '确认') {
  dialog.innerHTML =
    '<div class="row"><h3>' +
    esc(title) +
    '</h3>' +
    btn('关闭', 'close', 'link') +
    '</div><section>' +
    body +
    '</section><div class="error"></div>' +
    (cmd ? btn(label, cmd, 'primary full') : '')
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
}
function fields(root = dialog) {
  return Object.fromEntries(
    [...root.querySelectorAll('[name]')].map((el) => [
      el.name,
      el.type === 'number' ? Number(el.value) : el.value.trim(),
    ]),
  )
}
async function init() {
  config = await api('init')
  await refresh()
}
async function refresh() {
  const n = ++epoch
  const result = await api('view')
  if (n !== epoch) return
  data = result
  kind = data.me.kind
  showIdentity()
  dialog.close()
  if (!tab) tab = kind === 'user' ? '找服务' : '总览'
  if (!form)
    form = {
      city: data.cities.find((c) => c.live)?.name || '杭州',
      area: '西湖区',
      mode: '应急',
      service: Object.keys(data.fees)[0],
      day: data.tomorrow,
      period: '下午',
      budget: 0,
      years: 3,
      count: 1,
      step: 7,
      pet: 0,
    }
  draw()
}
function draw() {
  const tabs = {
    admin: [
      '总览',
      '订单管理',
      '材料审核',
      '售后维权',
      '员工日历',
      '员工资质',
      '账号管理',
      '城市服务',
      '收入对账',
      '排班薪资',
      '分佣明细',
      '退款中心',
      '系统设置',
      '操作日志',
    ],
    lead: ['总览', '订单管理', '团队员工', '员工日历', '排班薪资', '收入对账', '分佣明细'],
    worker: [
      '总览',
      '订单管理',
      '我的排班与工资',
      '排班资质',
      ...(data.staff[0]?.kind === '长期' ? ['排班薪资'] : []),
      '收入对账',
    ],
    user: ['找服务', '我的订单'],
  }[kind]
  tabs.push('消息中心')
  if (kind === 'admin' || kind === 'lead') tabs.push('经营分析')
  if (kind !== 'lead') tabs.push('应急大厅')
  const menu = tabs.map((t) => btn(t, 'tab:' + t, t === tab ? 'active' : '')).join('')
  $('nav').innerHTML = kind === 'user' ? menu : ''
  main.className = kind === 'user' ? 'wrap' : 'wrap console'
  if (tab === '找服务') {
    landing()
    match()
    return
  }
  if (kind === 'user') {
    main.innerHTML = '<div id="screen"></div>'
  } else
    main.innerHTML =
      '<aside><small>' +
      esc(data.me.name) +
      ' · ' +
      names[kind] +
      '</small>' +
      menu +
      '</aside><div id="screen"></div>'
  screen()
}
let catalogSearch = ''
let suggestTimer
function displayedPrice(s) {
  const terms = data.catalog.find((c) => c.service === s)
  return money(
    data.fees[s] + (form.mode === '应急' ? terms?.urgent || 0 : 0) - (terms?.discount || 0),
  )
}
function suggestionBar(items) {
  return items?.length
    ? '<small>相关服务</small>' +
        items
          .filter((s) => Object.hasOwn(data.fees, s))
          .map((s) =>
            btn(
              s + ' · ' + displayedPrice(s),
              'service:' + s,
              s === form.service ? 'primary' : 'soft',
            ),
          )
          .join('')
    : ''
}
let sampleIndex = 0
let category = '',
  keyword = '',
  pageIndex = 0,
  staffSearch = ''
function directory() {
  const names = Object.keys(data.fees).filter(
    (s) => (!category || data.groups[category].includes(s)) && s.includes(keyword),
  )
  return (
    names
      .map((s) =>
        btn(s + ' · ' + displayedPrice(s), 'service:' + s, s === form.service ? 'primary' : 'soft'),
      )
      .join('') || '<p>未找到服务，请更换关键词或分类。</p>'
  )
}
function pageRows(rows) {
  const filtered = rows.filter((w) =>
    [w.name, w.city, w.team, w.skills, w.kind, w.review].join(' ').includes(staffSearch),
  )
  pageIndex = Math.max(0, Math.min(pageIndex, Math.ceil(filtered.length / 12) - 1))
  return filtered.slice(pageIndex * 12, pageIndex * 12 + 12)
}
function pager(rows) {
  const n = rows.filter((w) =>
    [w.name, w.city, w.team, w.skills, w.kind, w.review].join(' ').includes(staffSearch),
  ).length
  pageRows(rows)
  return (
    '<div class="paging">' +
    input('teamQuery', '搜索人员', staffSearch, 'search', 'placeholder="姓名 / 机构 / 技能"') +
    btn('筛选', 'teamSearch', 'primary') +
    btn('上一页', 'page:-1') +
    '<small>第 ' +
    (pageIndex + 1) +
    ' / ' +
    Math.max(1, Math.ceil(n / 12)) +
    ' 页 · ' +
    n +
    ' 人</small>' +
    btn('下一页', 'page:1') +
    '</div>'
  )
}
function landing() {
  main.innerHTML = `<div class="hero"><small>禾邻到家　·　智能选人</small><h1>今天，家里需要什么？</h1><p>时间、服务、经验要求，一句话告诉我们。</p></div>
 <section class="panel"><div class="search"><b>✦</b><input maxlength="180" aria-label="服务需求" value="${esc(query)}">${btn('AI 解析', 'parse', 'primary')}</div>
 <div class="suggestions" aria-live="polite">${suggestionBar(lastIntent?.suggestions)}</div>
 ${config.demo && Object.keys(data.fees).length > 4 ? '<div class="sample">' + btn('换个需求示例', 'example', 'link') + '<small>可修改示例，再点击 AI 解析</small></div>' : ''}
 ${info ? '<div class="explain">' + esc(info) + (lastIntent ? btn('补充上一轮条件', 'follow', 'link') : '') + '</div>' : ''}
 <div class="services">${Object.keys(data.fees)
   .filter((s) => ['日常保洁', '深度保洁', '整理收纳', '上门做饭'].includes(s))
   .map((s, i) =>
     btn(s, 'service:' + s, form.service === s ? 'active' : '').replace(
       '>' + s + '</button>',
       `><svg viewBox="0 0 24 24" style="background:${['#d4eee2', '#dfebff', '#fee9ca', '#f6dede'][i]}" stroke="${['#197d60', '#4977b6', '#bb792a', '#ba6255'][i]}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="none"><path d="${icons[Object.keys({ 日常保洁: 1, 深度保洁: 1, 整理收纳: 1, 上门做饭: 1 }).indexOf(s)]}"/></svg><span><b>${s}</b><small>${displayedPrice(s)} / 次</small></span></button>`,
     ),
   )
   .join('')}</div>
 <details class="directory"><summary>全部服务（${Object.keys(data.fees).length}）　<span>已选 · ${esc(form.service || '请选择')}</span></summary>
 <div class="paging">${select('category', '分类', [['', '全部分类'], ...Object.keys(data.groups)], category)}${input('keyword', '搜索服务', keyword, 'search', 'placeholder="试试 空调、收纳"')}</div>
 <div class="options">${directory()}</div></details>
 <div class="filters">${select(
   'city',
   '城市',
   [...(!form.city ? [''] : []), ...data.cities.filter((c) => c.live).map((c) => c.name)],
   form.city,
 )}${data.regions[form.city] ? select('area', '区域', [...(!form.area ? [''] : []), ...data.regions[form.city]], form.area) : input('area', '区域', form.area)}${select('mode', '用工', ['', '应急', '长期'], form.mode)}${input('day', '服务日期', form.day, 'date', 'min="' + data.today + '"')}${select('period', '时段', ['', ...periods], form.period)}${input('years', '经验 ≥ 年', form.years, 'number', 'min="0"')}${input('budget', '每次上限 ¥', form.budget, 'number', 'min="0"')}${select(
   'pet',
   '宠物',
   [
     [0, '不限'],
     [1, '有宠物'],
   ],
   form.pet,
 )}${
   form.mode === '长期'
     ? select(
         'step',
         '频率',
         [
           [1, '每天'],
           [7, '每周'],
         ],
         form.step,
       ) + input('count', '次数', form.count, 'number', 'min="1" max="31"')
     : ''
 }${btn('⚡ 紧急呼叫', 'urgent', 'urgent')}</div>
 <details class="prefs" ${form.start || form.until ? 'open' : ''}><summary>时间、偏好与周期安排</summary><div class="filters">${select('priority', '排序偏好', ['综合推荐', '距离优先', '经验优先', '口碑优先', '熟悉优先'], form.priority) + input('minStars', '最低星级', form.minStars || 0, 'number', 'step=".1" min="0" max="5"') + input('maxKm', '最远 km', form.maxKm || 0, 'number', 'min="0" step=".1"') + input('start', '开始时间', form.start, 'time')}${input('minutes', '服务分钟', form.minutes || 120, 'number')}${form.mode === '长期' ? input('until', '截止日（优先于次数）', form.until, 'date') + input('week', '工作日 1–7', form.week || '12345') + input('monthly', '月预算 ¥', form.monthly || 0, 'number') : ''}</div></details>
 <small>预算填 0 表示不限。修改条件后自动匹配，发单前请核对。</small></section><div id="results"></div>`
}
async function match() {
  const n = ++epoch,
    box = $('#results')
  people = []
  if (!form.area || !form.city || !form.service || !form.mode || !form.day || !form.period) {
    box.innerHTML =
      '<article class="order">请补选城市、区域、服务、日期、时段与用工类型。</article>'
    return
  }
  box.textContent = '匹配档期中…'
  try {
    if (form.until && !form.week) form.week = '12345'
    const result = await api('match', form)
    if (n !== epoch) return
    if (!result.length) {
      const alt = await api('alternatives', form)
      if (n !== epoch) return
      box.innerHTML =
        '<article class="order"><h3>没有符合全部条件的人员</h3><p>保留技能、资质和预算要求，可改选以下档期。</p>' +
        (alt
          .map((x) =>
            btn(x.day + ' ' + x.period + ' · ' + x.count + ' 人', 'xAlt:' + x.day + ':' + x.period),
          )
          .join('') || '暂无替代时段，请调整条件') +
        '</article>'
      return
    }
    people = retry ? result.filter((w) => w.id !== retry.worker) : result
    box.innerHTML =
      (form.mode === '应急' && !retry
        ? '<div class="callstrip"><div><b>附近应急 · 首位接单即锁定</b><small>先邀请距离最近的 ' +
          Math.min(people.length, data.fanout) +
          ' 人，拒接自动递补</small></div>' +
          btn('呼叫附近人员', 'dispatchNow', 'primary') +
          '</div>'
        : '') +
      `<div class="row"><h2>为你推荐 <small>· ${people.length} 人可约</small></h2><small>${esc(form.priority || '综合推荐')} · 按条件筛选</small></div><div class="cards">${people
        .map(
          (w) =>
            `<article>${person(w)}<p>${[
              form.service,
              ...w.skills
                .split(',')
                .filter((s) => s !== form.service)
                .slice(0, 2),
            ]
              .map(tag)
              .join(
                '',
              )}</p><small>匹配分 ${w.score}　·　${w.times.length} 个时段均可约</small><div class="row"><span class="price">${money(w.fee)}<small> / 次</small></span>${btn('查看详情', 'detail:' + w.id, 'link')}${btn('预约', 'book:' + w.id, 'primary')}</div></article>`,
        )
        .join('')}</div>` +
      (people.length ? '' : '<article>暂无符合全部条件的员工，请修改时间、经验或预算。</article>')
  } catch (e) {
    if (n === epoch) box.textContent = e.message
  }
}
function filtered() {
  return data.orders.filter(
    (o) =>
      (!filter.city || filter.city === o.city) &&
      (!filter.date || o.slot.startsWith(filter.date)) &&
      (!filter.q || [o.id, o.name, o.team, o.service].join(' ').includes(filter.q)) &&
      (!filter.state || o.state === filter.state) &&
      (tab !== '材料审核' || o.state === '待审核') &&
      (tab !== '售后维权' || o.claim.oid),
  )
}
function screen() {
  const rows = filtered(),
    w = data.staff[0],
    admin = kind === 'admin'
  let body = '',
    tools = btn('刷新', 'refresh')
  const titles = {
    总览: kind === 'admin' ? '运营总览' : kind === 'worker' ? '我的工作台' : '团队概览',
  }
  if (
    [
      '总览',
      '我的订单',
      '订单管理',
      '材料审核',
      '售后维权',
      '经营分析',
      '消息中心',
      '收入对账',
      '分佣明细',
      '退款中心',
    ].includes(tab)
  ) {
    body =
      '<div class="filters refine">' +
      input('q', '搜索', filter.q, 'search', 'placeholder="订单 / 姓名 / 服务"') +
      select('city', '城市', ['', ...data.cities.map((c) => c.name)], filter.city) +
      input('date', '服务日', filter.date, 'date') +
      select('state', '状态', ['', ...new Set(data.orders.map((o) => o.state))], filter.state) +
      btn('清空', 'clear') +
      '</div>'
  }
  if (tab === '总览' || tab === '收入对账') {
    const metrics = [
      ['服务订单', rows.length],
      ['待接单', rows.filter((o) => o.state === '待接单').length],
      ['待审核', rows.filter((o) => o.state === '待审核').length],
      ['争议冻结', money(sum(rows, 'frozen'))],
      ['待结算净额', money(sum(rows, 'cents') - sum(rows, 'frozen') - sum(rows, 'paid'))],
    ]
    body +=
      '<div class="metrics">' +
      metrics
        .map(([k, v]) =>
          btn(k, 'metric:' + k).replace(
            '>' + k + '</button>',
            '><small>' + k + '</small><strong>' + v + '</strong></button>',
          ),
        )
        .join('') +
      '</div>'
    if (kind === 'worker') tools += btn(w.online ? '暂停接单' : '开启接单', 'switch', 'primary')
    if (tab === '总览') {
      const accepted = rows.filter(
        (o) => !['待接单', '已取消', '已拒单', '已超时'].includes(o.state),
      ).length
      body +=
        '<div class="analytics"><article><h3>服务分布</h3>' +
        data.services
          .filter((s) => rows.some((o) => o.service === s.name))
          .map((s) => {
            let n = rows.filter((o) => o.service === s.name).length
            return `<div class="bar">${s.name}<i><b style="width:${(100 * n) / Math.max(1, rows.length)}%"></b></i>${n}</div>`
          })
          .join('') +
        '</article><article><h3>履约进度</h3><div class="row"><div class="ring" style="--pct:' +
        (100 * accepted) / Math.max(rows.length, 1) +
        '%">' +
        (rows.length ? Math.round((100 * accepted) / rows.length) + '%' : '—') +
        '</div><div>接单占比<br><small>已接 ' +
        accepted +
        ' / ' +
        rows.length +
        ' 单<br>售后 ' +
        rows.filter((o) => o.claim.oid).length +
        ' 单<br>未读 ' +
        sum(rows, 'unread') +
        ' 条</small></div></div></article></div>'
    }
  }
  if (['总览', '我的订单', '订单管理', '材料审核', '售后维权'].includes(tab)) {
    body +=
      '<h2>' +
      (tab === '总览' ? '最近订单' : '订单明细') +
      '</h2>' +
      table(
        ['订单 / 服务', '人员', '服务时间', '金额', '状态', '操作'],
        rows
          .slice(0, tab === '总览' ? 6 : undefined)
          .map((o) => [
            '#' + o.id + ' · ' + o.service,
            esc(o.name),
            o.slot,
            money(o.fee),
            tag(o.state) +
              (o.support.oid && !o.support.done ? tag('待协调') : '') +
              (o.unread ? ' <b>+' + o.unread + '</b>' : ''),
            btn('详情', 'order:' + o.id, 'link') +
              (o.ops.length ? btn(o.ops[0], 'op:' + o.id + ':' + o.ops[0], 'primary') : ''),
          ]),
      )
  }
  if (tab === '收入对账') {
    body +=
      '<h2>线下结算登记</h2>' +
      table(
        ['订单', '净收入', '已登记', '待结 / 应追收', '操作'],
        rows
          .filter((o) => o.ledger.length)
          .map((o) => [
            o.id,
            money(o.cents),
            money(o.paid),
            money(o.cents - o.paid - o.frozen),
            admin && !o.paid && o.cents && !o.frozen
              ? btn('登记结算', 'payout:' + o.id)
              : tag(o.frozen ? '冻结' : o.paid ? '已登记' : '待核对'),
          ]),
      ) +
      '<h2>收支流水</h2>'
    tools += btn('导出 CSV', 'export', 'primary')
    body += table(
      ['订单', '人员', '机构', '变动', '金额', '时间', ''],
      finance(rows).map((row) => [...row.map(esc), btn('追溯', 'order:' + row[0])]),
    )
  }
  if (['员工资质', '团队员工', '排班资质'].includes(tab)) {
    if (kind !== 'worker') tools += btn('邀请员工', 'invite', 'primary')
    body +=
      (kind === 'worker' ? '' : pager(data.staff)) +
      '<div class="tiles">' +
      pageRows(data.staff)
        .map(
          (x) =>
            `<article>${person(x)}<p>${tag(x.kind)}${tag(x.active ? (x.online ? '接单中' : '暂停') : '停用')}${tag(x.team)}${tag(x.city)}</p>${esc(x.skills)}<p>资质 · ${esc(x.review)}<br><small>${esc(x.cert)} · 有效至 ${x.expires}</small></p>休息：${x.rest.join('、') || '未设置'}<div class="row">${btn('排班', 'rest:' + x.id)}${kind === 'worker' ? btn('提交资质', 'cert') + btn(x.pet ? '拒接宠物家庭' : '接受宠物家庭', 'pet') + (x.kind === '长期' ? btn(x.consent ? '关闭互通' : '同意接应急', 'consent') : '') : btn(x.active ? '停用' : '启用', 'active:' + x.id)}${admin && x.review === '待审核' ? btn('审核资质', 'verify:' + x.id, 'primary') : ''}</div></article>`,
        )
        .join('') +
      '</div>'
  }
  if (tab === '账号管理') {
    tools += btn('新增账号', 'enroll', 'primary')
    body =
      pager(data.accounts) +
      table(
        ['姓名', '角色', '机构', '状态', '账号操作'],
        pageRows(data.accounts).map((a) => [
          esc(a.name),
          names[a.kind],
          esc(a.team),
          tag(a.active ? '正常' : '停用'),
          a.id === 'admin'
            ? '—'
            : btn(a.active ? '停用' : '启用', 'active:' + a.id) + btn('重置邀请', 'reset:' + a.id),
        ]),
      )
  }
  if (tab === '城市服务') {
    tools += btn('新增城市', 'city', 'primary')
    body =
      '<div class="paging">' +
      input('catalogSearch', '城市或服务名', catalogSearch, 'search') +
      btn('查找', 'catalogSearch', 'primary') +
      btn('全部', 'catalogClear') +
      '</div>' +
      table(
        ['服务城市', '接单状态', '管理'],
        data.cities
          .map((c, i) =>
            !c.name.includes(catalogSearch)
              ? null
              : [
                  esc(c.name),
                  tag(c.live ? '已开通' : '已暂停'),
                  btn(c.live ? '暂停' : '开通', 'city:' + i),
                ],
          )
          .filter(Boolean),
      ) +
      '<h2>服务与定价</h2>' +
      table(
        ['服务', '单价', '状态', '操作'],
        data.services
          .map((s, i) =>
            !s.name.includes(catalogSearch)
              ? null
              : [s.name, money(s.fee), tag(s.live ? '上架' : '下架'), btn('修改', 'price:' + i)],
          )
          .filter(Boolean),
      )
  }
  if (tab === '系统设置')
    body =
      '<article id="settings">' +
      select(
        'on',
        '长期员工经本人同意可接应急单',
        [
          [0, '关闭'],
          [1, '开启'],
        ],
        data.cfg.bridge,
      ) +
      input('timeout', '应急响应期限（秒）', data.cfg.timeout, 'number') +
      input('radius', '服务半径（km）', data.cfg.radius, 'number') +
      btn('保存设置', 'settings', 'primary') +
      '</article>'
  if (tab === '操作日志')
    body = table(
      ['时间', '操作者', '操作', '参数或订单号'],
      data.audit.map((m) => [stamp(m.at), esc(m.actor), esc(m.action), esc(m.detail)]),
    )
  if (['员工日历', '我的排班与工资'].includes(tab)) body = calendarPanel()
  if (tab === '消息中心') body += inbox(rows)
  if (tab === '经营分析') body += insights(rows)
  if (tab === '应急大厅') body += rushPanel()
  if (tab === '系统设置')
    body +=
      '<article><h3>附近应急呼叫</h3>' +
      input('width', '同时邀请人数（1–6）', data.fanout, 'number', 'min="1" max="6"') +
      btn('保存邀请人数', 'fanout', 'primary') +
      '<p>拒接后按距离递补，最多选取 12 名候选。响应期限沿用派单设置。</p></article>'
  body += extraPanel(rows)
  $('#screen').innerHTML =
    '<div class="row"><h2>' + (titles[tab] || tab) + '</h2><div>' + tools + '</div></div>' + body
}
function finance(rows) {
  return rows.flatMap((o) =>
    o.ledger.map((l) => [o.id, o.name, o.team, l.kind, (l.cents / 100).toFixed(2), stamp(l.at)]),
  )
}
function detail(o) {
  const attach =
    (kind === 'worker' && o.state === '服务中') ||
    (kind === 'user' && ['已完成', '售后中', '处理中', '已办结'].includes(o.state))
  modal(
    '#' + o.id + ' · ' + o.service,
    `<p>${tag(o.state)} ${o.slot} · ${o.mode} · ${money(o.fee)}<br>${esc(o.name)} · ${esc(o.city + o.area)}<br>${esc(o.address)} ${esc(o.contact)}<br>${esc(o.note)}</p>
 ${o.deadline && o.state === '待接单' ? '<p>接单截止 ' + stamp(o.deadline) + '</p>' : ''}
 ${o.address && kind === 'worker' ? btn('复制导航地址', 'copy:' + o.id) + '<a target="_blank" rel="noopener noreferrer" href="https://www.google.com/maps/dir/?api=1&amp;destination=' + encodeURIComponent(o.city + o.area + o.address) + '">在 Google 地图中规划路线</a>' : ''}
 <div class="row">${o.ops.map((x) => btn(x, 'op:' + o.id + ':' + x, 'primary')).join('')}</div>
 ${kind === 'user' && o.retry ? (o.attempt < 3 ? btn('重新选人', 'retry:' + o.id) : '已连续邀请三次') + (!o.support.oid ? btn('转人工', 'support:' + o.id) : '已提交人工协调') : ''}
 ${kind === 'admin' && o.support.oid && !o.support.done ? btn('答复协调', 'resolve:' + o.id) : ''}
 ${
   o.collection?.ref
     ? '<p>线下收款 · ' +
       money(o.collection.amount) +
       '　已退 ' +
       money(
         sum(
           o.returns.filter((r) => r.state === '已退款'),
           'amount',
         ),
       ) +
       (kind === 'admin' ? '　流水 ' + esc(o.collection.ref) : '') +
       '</p>'
     : kind === 'admin' && o.state === '已完成' && o.fee
       ? btn('登记线下收款', 'collection:' + o.id)
       : ''
 }
 ${extraDetails(o)}${o.rating?.stars ? '<p>顾客评价：' + o.rating.stars + ' 星　' + esc(o.rating.comment) + '</p>' : kind === 'user' && o.fee && ['已完成', '已办结'].includes(o.state) ? btn('评价服务', 'reviewService:' + o.id) : ''}
 <h4>服务与售后材料</h4>${o.media.map((m, i) => btn('v' + m.rev + ' · ' + (m.mime.startsWith('video') ? '视频' : '图片') + (i + 1), 'file:' + m.id) + (attach && m.owner === data.me.id && m.rev === o.rev ? btn('移除', 'remove:' + o.id + ':' + m.id, 'link') : '')).join('') || '暂无附件'}
 ${attach ? '<input type="file" accept="image/png,image/jpeg,video/mp4" data-upload="' + o.id + '">' : ''}
 <h4>订单会话与时间线</h4><div class="thread" data-order="${o.id}">${o.msgs.map((m) => '<p><small>' + esc(m.sender) + ' · ' + stamp(m.at) + '</small><br>' + esc(m.body) + (m.picture ? btn('查看图片', 'chatFile:' + m.id) : '') + '</p>').join('')}</div>
 ${input('body', '发送消息', o.draft, 'text', 'maxlength="300"')}${btn('存草稿', 'xDraft:' + o.id)}${btn('发送', 'chat:' + o.id, 'primary')}<label>发送会话图片（JPG / PNG，5 MB 内）<input type="file" data-chat="${o.id}" accept="image/jpeg,image/png"></label>`,
  )
  $('.thread').scrollTop = $('.thread').scrollHeight
  if (o.unread) api('read', { id: o.id, last: o.msgs.at(-1).id }).catch(() => {})
}
function operation(o, op) {
  if (op === '完工' && !o.media.some((m) => m.rev === o.rev)) {
    detail(o)
    $('.error').textContent = '先选择完工图片或视频上传，再提交完工'
    return
  }
  modal(
    op + ' · #' + o.id,
    '<p>' +
      o.service +
      ' · ' +
      o.slot +
      ' · ' +
      money(o.fee) +
      '</p>' +
      o.media.map((m) => btn('查看材料 v' + m.rev, 'file:' + m.id)).join('') +
      input('body', '备注 / 处理说明') +
      disputeFields(op),
    'act:' + o.id + ':' + op,
    '确认' + op,
  )
}
let chatPending = null
let retry
let change
function confirmAction(title, op, d, extra = '') {
  change = { op, d }
  modal(title, extra || '<p>确认执行该操作？</p>', 'manage')
}
async function handle(cmd) {
  const [a, id, arg] = cmd.split(':'),
    o = data?.orders.find((r) => r.id === +id),
    w = data?.staff.find((r) => r.id === +id),
    self = data?.staff[0]
  if (a === 'collection')
    return confirmAction(
      '核对线下实收 ' + money(o.fee) + '（仅登记，不扣款）',
      'collect',
      { id: o.id, amount: o.fee },
      input('ref', '外部收款流水号'),
    )
  if (a === 'dispatchNow' && people.length) {
    const x = people[0]
    return modal(
      '附近多人呼叫',
      '<h3>' +
        esc(form.service) +
        ' · ' +
        money(x.fee) +
        '</h3><p>' +
        esc(
          form.city +
            form.area +
            ' · ' +
            form.day +
            form.period +
            ' ' +
            (form.start || '') +
            ' · ' +
            (form.minutes || 120) +
            ' 分钟',
        ) +
        '</p><p>首位接单者获得订单。' +
        data.cfg.timeout +
        ' 秒内无人接单则自动结束，接单前可撤回。</p>' +
        input('contact', '联系人', config.demo ? '样例顾客' : '') +
        input('address', '详细地址', config.demo ? '演示路 1 号' : '') +
        input('note', '备注', query),
      'launchPool',
      '确认呼叫',
    )
  }
  if (a === 'launchPool') {
    const d = { ...form, ...fields(), fee: people[0].fee }
    const key = JSON.stringify(d)
    if (pending?.key !== key) pending = { key, nonce: crypto.randomUUID() }
    await api('broadcast', { ...d, key: pending.nonce })
    pending = null
    tab = '应急大厅'
    return refresh()
  }
  if (['claim', 'decline', 'withdraw'].includes(a)) {
    const result = await api(a, { id: +id })
    await refresh()
    if (result.oid) detail(data.orders.find((x) => x.id === result.oid))
    return
  }
  if (a === 'fanout') {
    await api('fanout', { width: +$('[name=width]').value })
    await refresh()
    return toast('邀请人数已更新')
  }
  if (a === 'catalogClear' || a === 'catalogSearch') {
    catalogSearch = a === 'catalogClear' ? '' : $('[name=catalogSearch]').value.trim()
    return screen()
  }
  if (a === 'example') {
    const cities = data.cities.filter((c) => c.live && data.regions[c.name])
    if (!cities.length) return
    const j = sampleIndex++,
      city = cities[(j * 17 + 2) % cities.length].name
    const skills = Object.keys(data.fees).slice(4)
    const s = skills[(j * 23 + 40) % skills.length],
      area = data.regions[city][j % 3]
    query =
      city +
      area +
      [
        '明天下午三点临时' + s + '，预算三百元',
        '后天上午长期' + s + '，每周一次，共四次，口碑优先',
        '明天临时' + s + '，下午两点到四点，至少三年经验',
        '后天晚上临时' + s + '，有猫，五公里以内',
      ][j % 4]
    $('.search input').value = query
    $('.search input').focus()
    return
  }
  if (a === 'page') {
    pageIndex += Number(id)
    return screen()
  }
  if (a === 'teamSearch') {
    staffSearch = $('[name=teamQuery]').value.trim()
    pageIndex = 0
    return screen()
  }
  if (a === 'tab') {
    staffSearch = ''
    catalogSearch = ''
    pageIndex = 0
  }
  if (a === 'xAlt') {
    form.day = id
    form.period = arg
    form.start = ''
    landing()
    return match()
  }
  if (a.startsWith('x')) return advanced(a, id, arg)
  if (a === 'reviewService')
    return confirmAction(
      '评价服务',
      'rate',
      { id: o.id },
      input('stars', '星级（1–5）', 5, 'number') + input('comment', '评价内容'),
    )
  if (a === 'day') {
    dayPick = id
    return screen()
  }
  if (a === 'monthNow') {
    monthPick = dayPick = ''
    return screen()
  }
  if (a === 'payCsv') return downloadPay()
  if (a === 'pwForm') {
    modal(
      '修改密码',
      input('old', '当前密码', '', 'password') +
        input('password', '新密码（至少6位）', '', 'password'),
      'changePw',
      '确认并退出',
    )
    dialog.querySelectorAll('input[type=password]').forEach((field) => {
      field.parentNode.classList.add('pw')
      eye(field)
    })
    return
  }
  if (a === 'changePw') {
    await api('password', fields())
    location.replace('/')
    return
  }

  if (a === 'close') return dialog.close()
  if (a === 'tab' || a === 'metric') {
    retry = null
    tab =
      a === 'tab'
        ? id
        : id === '待结算净额'
          ? '收入对账'
          : id === '争议冻结'
            ? '售后维权'
            : '订单管理'
    filter = a === 'metric' ? { ...filter, state: ['待接单', '待审核'].includes(id) ? id : '' } : {}
    return refresh()
  }
  if (a === 'refresh') return refresh()
  if (a === 'clear') {
    filter = {}
    return screen()
  }
  if (a === 'retry') {
    retry = o
    form = {
      ...form,
      ...o.prefs,
      mode: '应急',
      day: o.slot.slice(0, 10),
      period: o.slot.slice(10),
      count: 1,
      city: o.city,
      area: o.area,
      service: o.service,
    }
    tab = '找服务'
    info = '改派 #' + o.id + ' · 已排除上一位员工，确认后发送新邀请'
    return refresh()
  }
  if (a === 'payout')
    return confirmAction('确认已线下结算 ' + money(o.cents), 'payout', { id: o.id, cents: o.cents })
  if (a === 'support') return confirmAction('转平台人工协调', a, { id: o.id })
  if (a === 'resolve')
    return confirmAction('人工协调结果', a, { id: o.id }, input('body', '处理说明'))
  if (['parse', 'follow', 'service', 'urgent'].includes(a)) {
    retry = null
    if (a === 'parse' || a === 'follow') {
      const q = query,
        r = await api('parse', { text: q, context: a === 'follow' ? form : null })
      if (q !== query) return
      lastIntent = r
      if (r.shortQuery) {
        form.service = r.service
        if (r.city) {
          form.city = r.city
          form.area = r.area || data.regions[r.city]?.[0] || ''
        }
        info =
          (r.service ? '识别为 ' + r.service : '请从相关服务中选择') +
          ' · 沿用当前时间和筛选条件，可继续调整'
        landing()
        return match()
      }
      form = {
        ...form,
        service: r.service,
        mode: r.mode,
        period: r.period,
        day: r.day,
        years: r.years,
        budget: r.budget,
        city: r.city ?? form.city,
        area: r.missing.includes('唯一区域')
          ? ''
          : r.area ||
            (r.city && r.city !== form.city ? data.regions[r.city]?.[0] : form.area) ||
            '',
        pet: +r.pet,
        minutes: r.minutes,
        start: r.start,
        step: r.step,
        count: r.count,
        monthly: r.monthly || 0,
        priority: r.priority,
        minStars: r.minStars,
        maxKm: r.maxKm,
        until: '',
        week: '12345',
      }
      info =
        (r.service ? '识别为 ' + r.service : '服务不明确') +
        ' · ' +
        (r.missing.length ? '请补选' + r.missing.join('、') : '条件已填入，请核对') +
        ' · 本地分类模型'
    } else if (a === 'service') {
      form.service = id
      info = '已选择 ' + id + ' · 请核对服务时间与条件'
    } else {
      form.mode = '应急'
      form.start = ''
      form.until = ''
      form.monthly = 0
      form.count = 1
      form.day = data.period ? data.today : data.tomorrow
      form.period = data.period || '上午'
      info = '最近可选时段 · 确认后发出限时邀请，' + data.cfg.timeout + ' 秒未接单将释放档期'
    }
    landing()
    return match()
  }
  if (a === 'detail' || a === 'book') {
    const x = people.find((w) => w.id === +id)
    if (!x) return
    if (a === 'detail')
      return modal('人员详情', profile(x), 'book:' + x.id, '下一步 · 填写预约信息')
    modal(
      '确认预约',
      profile(x) +
        input(
          'contact',
          '联系人与联系方式',
          retry?.contact || (config.demo ? '顾客（样例）' : ''),
        ) +
        input('address', '上门地址', retry?.address || (config.demo ? '示例路 1 号' : '')) +
        input('note', '备注', retry?.note || query),
      'submit:' + id,
      '确认并发单',
    )
    return
  }
  if (a === 'submit') {
    const x = people.find((w) => w.id === +id)
    const args = {
      ...form,
      ...fields(),
      worker: x.id,
      fee: x.fee,
      quote: x.windows,
      parent: retry?.id,
    }
    const key = JSON.stringify(args)
    if (pending?.key !== key) pending = { key, nonce: crypto.randomUUID() }
    await api('book', { ...args, key: pending.nonce })
    pending = null
    retry = null
    tab = '我的订单'
    filter = {}
  } else if (a === 'order') return detail(o)
  else if (a === 'op') return operation(o, arg)
  else if (a === 'act')
    await api(arg, {
      ...fields(),
      id: o.id,
      rev: o.rev,
      refund: Math.round((fields().refund || 0) * 100),
    })
  else if (a === 'chat' || a === 'remove') {
    const content = JSON.stringify([data.me.id, o.id, fields().body])
    if (chatPending?.content !== content) chatPending = { content, key: crypto.randomUUID() }
    await api(a === 'chat' ? 'chat' : 'deleteFile', {
      id: o.id,
      body: fields().body,
      key: chatPending.key,
      rev: o.rev,
      file: +arg,
    })
    chatPending = null
    await refresh()
    return detail(data.orders.find((x) => x.id === o.id))
  } else if (a === 'file' || a === 'chatFile') {
    const blob = await api(a, { id: +id }),
      url = URL.createObjectURL(blob)
    urls.push(url)
    $('#preview')?.remove()
    dialog
      .querySelector('section')
      .insertAdjacentHTML(
        'afterbegin',
        '<div id="preview">' +
          (blob.type.startsWith('video')
            ? '<video controls src="' + url + '"></video>'
            : '<img src="' + url + '">') +
          '</div>',
      )
    dialog.scrollTop = 0
    return
  } else if (a === 'copy') {
    await navigator.clipboard.writeText(o.city + o.area + o.address)
    return toast('地址已复制')
  } else if (a === 'settings') {
    const d = fields($('#settings'))
    return confirmAction('修改派单设置', 'settings', { ...d, on: +d.on })
  } else if (['switch', 'consent', 'pet'].includes(a))
    await api(a, { on: +!self[a === 'switch' ? 'online' : a] })
  else if (a === 'city') {
    const c = data.cities[id]
    return confirmAction(
      c ? '变更 ' + c.name : '开通城市',
      a,
      c ? { name: c.name, on: +!c.live } : { on: 1 },
      c ? '' : input('name', '城市名'),
    )
  } else if (a === 'price') {
    const s = data.services[id]
    return confirmAction(
      s.name,
      a,
      { name: s.name },
      input('fee', '单价（分）', s.fee, 'number') +
        select(
          'on',
          '状态',
          [
            [1, '上架'],
            [0, '下架'],
          ],
          s.live,
        ),
    )
  } else if (a === 'invite')
    return confirmAction(
      '邀请员工',
      a,
      {},
      input('name', '姓名') +
        (kind === 'admin' ? input('team', '机构', '青禾') : '') +
        select(
          'city',
          '城市',
          data.cities.map((x) => x.name),
        ) +
        select('kind', '类型', ['应急', '长期']) +
        input('years', '经验', 1, 'number') +
        input('skills', '技能（英文逗号分隔）', '日常保洁'),
    )
  else if (a === 'enroll')
    return confirmAction(
      '新增账号',
      a,
      {},
      input('name', '姓名') +
        select('kind', '类型', [
          ['user', '顾客'],
          ['lead', '负责人'],
        ]) +
        input('team', '机构'),
    )
  else if (a === 'reset') return confirmAction('重置邀请并解除原绑定', a, { account: id })
  else if (a === 'active')
    return confirmAction('更改账号状态', a, {
      worker: +id,
      account: id,
      on: +!(data.accounts.find((x) => x.id === id) || w).active,
    })
  else if (a === 'rest')
    return confirmAction(
      '排班 · ' + w.name,
      a,
      { worker: w.id },
      input('day', '日期', data.tomorrow, 'date') +
        select('period', '时段', periods) +
        select('on', '安排', [
          [1, '休息'],
          [0, '恢复'],
        ]),
    )
  else if (a === 'cert')
    return confirmAction(
      '提交资质后需重新审核',
      a,
      {},
      input('cert', '资质名称及凭证编号') +
        input('expires', '有效期', self.expires, 'date') +
        '<label>资质凭证 PNG / JPG<input id="certFile" type="file" accept="image/png,image/jpeg"></label>',
    )
  else if (a === 'verify')
    return confirmAction(
      '审核 ' + w.name,
      a,
      { worker: w.id, rev: w.rev },
      '<p>' +
        esc(w.cert) +
        ' · ' +
        w.expires +
        '</p>' +
        select('on', '审核', [
          [1, '通过'],
          [0, '退回'],
        ]) +
        input('reason', '退回原因'),
    )
  else if (a === 'manage') {
    const args = { ...change.d, ...fields() }
    if ('on' in args) args.on = +args.on
    const proof = $('#certFile')?.files[0]
    if (proof)
      args.base64 = await new Promise((resolve, reject) => {
        const r = new FileReader()
        r.onload = () => resolve(r.result.split(',')[1])
        r.onerror = reject
        r.readAsDataURL(proof)
      })
    if (change.op === 'zone') {
      for (const k of ['lat', 'lng']) args[k] = args[k] === '' ? null : +args[k]
    }
    const result = await api(change.op, args)
    config = await api('init')
    await refresh()
    if (result.code) return modal('请妥善保存一次展示的密钥', '<p>' + esc(result.code) + '</p>')
    return toast('设置已更新')
  } else if (a === 'export') {
    const csv = [['订单', '人员', '机构', '类型', '元', '时间'], ...finance(filtered())]
      .map((row) =>
        row
          .map(
            (v) =>
              '"' +
              String(v)
                .replace(/^[=+@]/, "'$&")
                .replaceAll('"', '""') +
              '"',
          )
          .join(','),
      )
      .join('\r\n')
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob(['\ufeff' + csv]))
    link.download = '收入对账.csv'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 5000)
    return
  }
  await refresh()
  toast('操作已保存')
}
async function guard(fn) {
  if (busy) return
  busy = true

  try {
    await fn()
  } catch (e) {
    if (dialog.open) $('.error').textContent = e.message
    else toast(e.message)
  } finally {
    busy = false
  }
}
document.onclick = (e) => {
  const cmd = e.target.closest('button')?.dataset.cmd
  if (cmd) guard(() => handle(cmd))
  if (e.target.id === 'logout')
    guard(async () => {
      await api('logout')

      location.replace('/')
    })
}
dialog.onclose = () => {
  urls.forEach(URL.revokeObjectURL)
  urls = []
}
document.onchange = (e) => {
  const el = e.target
  if (el.closest('.workerFilter')) {
    if (el.name === 'staffId') workerPick = el.value
    if (el.name === 'payPeriod') monthPick = el.value
    dayPick = ''
    screen()
    return
  }
  if (el.dataset.chat && el.files[0])
    return guard(async () => {
      const f = el.files[0],
        id = +el.dataset.chat
      if (f.size > 5242880) throw Error('图片超过5 MB')
      const base64 = await new Promise((resolve, reject) => {
        const r = new FileReader()
        r.onload = () => resolve(r.result.split(',')[1])
        r.onerror = reject
        r.readAsDataURL(f)
      })
      await api('chatImage', { id, base64 })
      await refresh()
      detail(data.orders.find((x) => x.id === id))
    })
  if (el.dataset.upload && el.files[0])
    return guard(async () => {
      const o = data.orders.find((x) => x.id === +el.dataset.upload)
      const f = el.files[0]
      if (f.size > 52428800) throw Error('附件过大')
      $('.error').textContent = '正在上传…'
      const key = await crypto.subtle
        .digest('SHA-256', await f.arrayBuffer())
        .then((hash) => Array.from(new Uint8Array(hash)).join('-'))
        .then((s) => s.slice(0, 120))
      const total = Math.ceil(f.size / 524288)
      if (!total) throw Error('空文件')
      for (let index = 0; index < total; index++) {
        const base64 = await new Promise((resolve, reject) => {
          const r = new FileReader()
          r.onload = () => resolve(r.result.split(',')[1])
          r.onerror = reject
          r.readAsDataURL(f.slice(index * 524288, (index + 1) * 524288))
        })
        const x = await api('chunk', { id: o.id, rev: o.rev, key, total, index, base64 })
        $('.error').textContent = '上传进度 ' + Math.round((100 * (index + 1)) / total) + '%'
        if (x.complete) break
      }
      await refresh()
      detail(data.orders.find((x) => x.id === o.id))
    })
  if (el.closest('.roster')) {
    if (el.name === 'month') calendarMonth = el.value
    else {
      selectedWorker = el.value
      calendarMonth = ''
    }
    screen()
    return
  }
  if (el.closest('.refine')) {
    filter = fields($('.refine'))
    screen()
  }
  if (el.closest('.directory')) {
    if (el.name !== 'category') return
    category = el.value
    $('.options').innerHTML = directory()
    return
  }
  if (el.closest('.panel') && el.name) {
    form[el.name] = [
      'pet',
      'step',
      'years',
      'budget',
      'count',
      'monthly',
      'minutes',
      'maxKm',
      'minStars',
    ].includes(el.name)
      ? +el.value
      : el.value
    if (el.name === 'city') {
      form.area = data.regions[el.value]?.[0] || ''
      landing()
    }
    if (el.name === 'period') form.start = ''
    if (el.name === 'mode') {
      form.until = ''
      form.monthly = 0
      form.count = 1
      retry = null
      landing()
    }
    match()
  }
}
document.oninput = (e) => {
  if (e.target.name === 'keyword') {
    keyword = e.target.value.trim()
    $('.options').innerHTML = directory()
  }
  if (e.target.closest('.search')) {
    query = e.target.value
    clearTimeout(suggestTimer)
    const q = query.trim(),
      box = $('.suggestions')
    box.replaceChildren()
    if (q)
      suggestTimer = setTimeout(async () => {
        try {
          const r = await api('parse', { text: q })
          if (q === query.trim() && box.isConnected) box.innerHTML = suggestionBar(r.suggestions)
        } catch {}
      }, 320)
  }
}
document.onkeydown = (e) => {
  if (e.key === 'Enter' && e.target.closest('.search')) $('.search button').click()
}
setInterval(async () => {
  if (
    tab === '找服务' ||
    !data ||
    busy ||
    dialog.open ||
    document.hidden ||
    document.activeElement.matches('input,select,textarea') ||
    tab === '系统设置'
  )
    return
  const n = epoch
  try {
    const status = await api('version')
    if (n !== epoch || status.version === data.version) return
    const d = await api('view')
    if (n === epoch && !busy && !dialog.open && JSON.stringify(d) !== JSON.stringify(data)) {
      if (kind === 'worker' && d.calls.some((r) => !data.calls.some((old) => old.id === r.id)))
        toast('收到附近呼叫，请进入应急大厅')
      else if (sum(d.orders, 'unread') > sum(data.orders, 'unread'))
        toast('收到新订单消息，请查看消息中心')
      data = d
      screen()
    }
  } catch {}
}, 8000)
setInterval(async () => {
  const el = dialog.open && $('.thread')
  if (!el || busy || document.hidden) return
  const o = data.orders.find((x) => x.id === Number(el.dataset.order))
  const after = o?.msgs.at(-1)?.id || 0
  try {
    const r = await api('since', { id: o.id, after })
    if (!dialog.open || $('.thread') !== el || busy || after !== (o.msgs.at(-1)?.id || 0)) return
    if (r.rev !== o.rev) $('.error').textContent = '订单状态已更新，关闭后请刷新'
    for (const m of r.messages) {
      o.msgs.push(m)
      el.insertAdjacentHTML(
        'beforeend',
        '<p><small>' +
          esc(m.sender) +
          ' · ' +
          stamp(m.at) +
          '</small><br>' +
          esc(m.body) +
          (m.picture ? btn('查看图片', 'chatFile:' + m.id) : '') +
          '</p>',
      )
    }
    if (r.messages.length) {
      el.scrollTop = el.scrollHeight
      await api('read', { id: o.id, last: o.msgs.at(-1).id })
    }
  } catch {}
}, 4000)
guard(init)
