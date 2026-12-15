const creds = (role) => ({
  username: 'demo_' + role,
  password: process.env.HELIN_QA_PASSWORD,
  kind: /^\d+$/.test(role) ? 'worker' : role,
})
// Preview compiled WXML with HTML stand-ins. No native platform APIs are exercised.
const fs = require('node:fs'),
  path = require('node:path'),
  { chromium } = require('playwright-core')
const src = require('miniprogram-compiler').wxmlToJs(path.resolve('mini'))
const render = new Function('global', 'window', src)({}, {})('pages/home/index.wxml')
const escape = (x) =>
  String(x ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('"', '&quot;')
function html(node) {
  if (typeof node !== 'object') return escape(node)
  const tag = node.tag.slice(3),
    a = node.attr || {}
  if (tag === 'input')
    return '<input value="' + escape(a.value) + '" placeholder="' + escape(a.placeholder) + '">'
  if (tag === 'switch') return '<span class="switch">' + (a.checked ? '开' : '关') + '</span>'
  const name = { view: 'div', text: 'span', picker: 'section', page: 'main' }[tag] || tag
  return (
    '<' +
    name +
    ' class="' +
    escape(a.class) +
    '">' +
    node.children.map(html).join('') +
    '</' +
    name +
    '>'
  )
}
let controller
global.Page = (p) => {
  controller = p
}
require('./mini/pages/home/index.js')
const css = fs
  .readFileSync('mini/pages/home/index.wxss', 'utf8')
  .replaceAll('page {', 'main {')
  .replaceAll('picker', 'section')
  .replaceAll('text,', 'span,')
  .replace(/([0-9]+)rpx/g, (_, n) => n * 0.52 + 'px')
;(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const page = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1.5 })
    const shot = async (name, tree) => {
      await page.setContent(
        '<meta charset="utf-8"><style>body{margin:0;font-family:Microsoft YaHei} *{box-sizing:border-box;min-width:0}input,button{display:block;width:100%;font:inherit;border:0;padding:8px}button{padding:10px}.switch{background:#ddd;border-radius:20px;padding:3px 10px}small{display:block;text-align:center;background:#153e35;color:white;padding:7px}' +
          css +
          '</style><small>微信模板模拟预览　·　' +
          name +
          '</small>' +
          html(tree),
      )
      if (await page.evaluate(() => document.documentElement.scrollWidth > 390))
        throw Error('overflow ' + name)
    }
    for (const [role, tab, code, name] of [
      ['user', '找服务', 'customer', '顾客端'],
      ['1', '订单', 'worker', '员工端'],
      ['lead', '团队', 'lead', '机构负责人'],
    ]) {
      let token = ''
      const api = async (op, d = {}) =>
        (
          await fetch('http://127.0.0.1:8777/api/' + op, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
            body: JSON.stringify(d),
          })
        ).json()
      token = (await api('login', creds(role))).token
      const d = await api('view')
      const f = { ...controller.data.f, day: d.tomorrow }
      const people = await api('match', f)
      const tree = render({
        ...controller.data,
        ...d,
        tab,
        tabs:
          role === 'user'
            ? ['找服务', '订单']
            : ['订单', role === 'lead' ? '团队' : '我的排班', '收入'],
        demo: false,
        f,
        people,
        shown: d.orders,
        ...controller.teamChunk(d.staff),
        active: role === '1' ? d.orders.find((o) => o.state === '待审核') : null,
        analysis: '本地模型已解析，请确认条件',
        cities: ['杭州'],
      })
      await shot(name, tree)
      await page.screenshot({ path: 'docs/mini-' + code + '.png', fullPage: true })
      console.log(code, 'preview')
    }
    await page.setViewportSize({ width: 560, height: 290 })
    await page.setContent(
      '<style>body{background:#f1f6ee;padding:24px;font-family:Microsoft YaHei;color:#174d40}div{background:white;border-radius:12px;padding:24px}p{color:#568572}</style><div>禾邻家政　/　附件测试样本<h2>居家服务 · 完工记录</h2><p>✓　按清单完成服务　　　　✓　已复核服务范围</p><hr>虚构样例，仅用于验证材料上传和显示</div>',
    )
    await page.screenshot({ path: 'tests/sample.png' })
  } finally {
    await b.close()
  }
})()
