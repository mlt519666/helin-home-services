const creds = (role) => ({
  username: 'demo_' + role,
  password: process.env.HELIN_QA_PASSWORD,
  kind: /^\d+$/.test(role) ? 'worker' : role,
})
// Run the actual Page controller with wx.request mapped to the isolated HTTP server.
const assert = require('node:assert/strict'),
  fs = require('node:fs')
let page,
  errors = []
global.getApp = () => ({ globalData: { api: 'http://127.0.0.1:8777/api/' } })
global.Page = (p) => {
  page = p
}
global.wx = {
  showModal: (o) => (o.success ? o.success({ confirm: true }) : errors.push(o.content)),
  showToast: () => {},
  store: new Map(),
  getStorageSync(k) {
    return this.store.get(k)
  },
  setStorageSync(k, v) {
    this.store.set(k, v)
  },
  removeStorageSync(k) {
    this.store.delete(k)
  },
  request: async (o) => {
    try {
      const r = await fetch(o.url, {
        method: o.method,
        headers: o.header,
        body: JSON.stringify(o.data),
      })
      const data = o.responseType === 'arraybuffer' ? await r.arrayBuffer() : await r.json()
      o.success({ statusCode: r.status, data })
    } catch (e) {
      errors.push(e)
      o.fail(e)
    }
  },
}
require('./mini/pages/home/index.js')
page.setData = function (d) {
  for (let [k, v] of Object.entries(d)) {
    const parts = k.split('.'),
      key = parts.pop()
    let container = parts.reduce((a, b) => a[b], page.data)
    container[key] = v
  }
}
const event = (dataset) => ({ currentTarget: { dataset } })
const delay = () => new Promise((r) => setTimeout(r, 60))
async function wait(test) {
  for (let i = 0; i < 60; i++) {
    if (test()) return
    await delay()
  }
  throw Error('timeout ' + errors.join())
}
;(async () => {
  const wxml = fs.readFileSync('mini/pages/home/index.wxml', 'utf8')
  for (const m of wxml.matchAll(/bind\w+="(\w+)"/g))
    assert.equal(typeof page[m[1]], 'function', m[1])
  await page.onLoad()
  page.reveal()
  assert.equal(page.data.visible, true)
  page.reveal()
  await page.login({ ...creds('user'), remember: true })
  assert.equal(wx.store.size, 1)
  page.setData({ me: null })
  await page.onLoad()
  assert.equal(page.data.me.kind, 'user')
  page.setData({ text: '冷气' })
  await page.parse()
  assert.equal(page.data.f.service, '空调清洗')
  assert.equal(page.data.me.kind, 'user')
  page.setData({ text: '明天晚上临时收纳，三年经验', address: '样例地址', contact: '顾客' })
  await page.parse()
  assert.equal(page.data.f.service, '整理收纳')
  assert.equal(page.data.people[0].id, 2)
  page.select(event({ i: 0 }))
  await page.book()
  const o = page.data.orders[0]
  assert.equal(o.worker, 2)
  await page.open(event({ id: o.id }))
  page.setData({ body: '请提前联系' })
  await page.action(event({ op: 'chat' }))
  await page.logout()
  assert.equal(wx.store.size, 0)
  await page.login(creds('2'))
  await page.open(event({ id: o.id }))
  assert.equal(page.data.active.msgs.at(-1).body, '请提前联系')
  for (const op of ['接单', '到达', '开工']) await page.action(event({ op }))
  assert.equal(page.data.active.state, '服务中')
  wx.chooseMedia = (o) => o.success({ tempFiles: [{ tempFilePath: 'tests/sample.png', size: 68 }] })
  wx.getFileSystemManager = () => ({
    readFile: (o) => o.success({ data: fs.readFileSync(o.filePath).toString('base64') }),
  })
  let copied = '',
    point = null
  wx.setClipboardData = (x) => {
    copied = x.data
  }
  wx.openLocation = (x) => {
    point = x
  }
  page.nav()
  assert(copied.includes('样例地址'))
  page.setData({ 'active.lat': 30.25, 'active.lng': 120.15 })
  page.nav()
  assert.equal(point.latitude, 30.25)
  page.sendPicture()
  await wait(() => !page.data.busy && page.data.active.msgs.some((m) => m.picture))
  assert.equal(page.data.active.media.length, 0)
  page.upload()
  await wait(() => !page.data.busy && page.data.active.media.length)
  page.setData({ body: '已完成' })
  await page.action(event({ op: '完工' }))
  assert.equal(page.data.active.state, '待审核')
  await page.logout()
  await page.login(creds('lead'))
  assert.ok(page.data.orders.some((x) => x.id === o.id))
  assert.ok(!page.data.staff.some((x) => x.team !== '青禾'))
  assert.equal(page.data.staff.length, 8)
  page.teamPage(event({ delta: 1 }))
  assert.equal(page.data.current, 1)
  page.setData({ teamQuery: '杭州' })
  page.teamPage(event({ delta: 0 }))
  assert(page.data.staff.every((x) => x.city === '杭州'))
  const longWorker = page.data.staff.find((x) => x.id === 4)
  assert(longWorker.contract.salary > 0)
  assert(longWorker.shifts.length > 0)
  assert(page.data.orders.some((o) => o.split.agency > 0))
  await page.logout()
  await page.login(creds('user'))
  page.setData({ text: '明天下午临时日常保洁', contact: '顾客', address: '测试地址' })
  await page.parse()
  page.select(event({ i: 0 }))
  await page.book(event({ rush: 1 }))
  const entry = page.data.calls[0]
  assert.equal(entry.state, '呼叫中')
  await page.logout()
  await page.login(creds('3'))
  assert(page.data.calls.some((x) => x.id === entry.id))
  await page.rushAction(event({ id: entry.id, op: 'claim' }))
  assert(page.data.orders.some((x) => x.address === '测试地址' && x.state === '待上门'))
  assert.equal(errors.length, 0, String(errors))
  console.log('PASS mini controller / HTTP / simulated wx adapter')
})()
