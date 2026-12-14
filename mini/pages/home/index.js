const root = () => getApp().globalData.api
let token = '',
  serial = 0
function call(op, data = {}, file = false) {
  return new Promise((resolve, reject) =>
    wx.request({
      url: root() + encodeURIComponent(op),
      data,
      method: 'POST',
      responseType: file ? 'arraybuffer' : 'text',
      header: { Authorization: 'Bearer ' + token, 'content-type': 'application/json' },
      timeout: 60000,
      success: (r) =>
        r.statusCode === 200
          ? resolve(r.data)
          : reject(Error(r.data.error || '请重新登录或核对权限')),
      fail: () => reject(Error('无法连接服务，请检查网络与域名')),
    }),
  )
}
const err = (e) =>
  wx.showModal({
    title: '操作提示',
    content: e.message || e.errMsg || '操作失败',
    showCancel: false,
  })
const ok = (title) => wx.showToast({ title, icon: 'none' })
const confirm = (title, content) =>
  new Promise((resolve) =>
    wx.showModal({
      title,
      content,
      success: (r) => resolve(r.confirm),
      fail: () => resolve(false),
    }),
  )
const form = {
  service: '日常保洁',
  mode: '应急',
  area: '西湖区',
  city: '杭州',
  day: '',
  period: '下午',
  count: 1,
  step: 7,
  years: 0,
  budget: 0,
  pet: 0,
}
Page({
  data: {
    text: '明天下午临时打扫卫生',
    tab: '找服务',
    roles: [],
    f: { ...form },
    services: [],
    periods: ['上午', '下午', '晚上'],
    modes: ['应急', '长期'],
    people: [],
    contact: '',
    address: '',
    note: '',
    teams: ['应急', '长期'],
    kind: '应急',
    hint: '',
    body: '',
    query: '',
    busy: false,
  },
  async onLoad() {
    try {
      const cfg = await call('init')
      this.setData({
        demo: cfg.demo,
        wxEnabled: cfg.wx,
        roles: cfg.roles.filter((r) => r.kind !== 'admin'),
      })
      if (cfg.demo) await this.login({ role: 'user' })
    } catch (e) {
      err(e)
    }
  },
  onShow() {
    if (token && this.data.me) this.refresh()
    clearInterval(this.poll)
    this.poll = setInterval(() => {
      if (token && !this.data.busy && this.data.tab === '订单') this.refresh(true)
    }, 10000)
  },
  onPullDownRefresh() {
    this.refresh().finally(() => wx.stopPullDownRefresh())
  },
  onHide() {
    clearInterval(this.poll)
  },
  onUnload() {
    clearInterval(this.poll)
    serial++
  },
  async login(d) {
    try {
      const session = await call('login', d)
      token = session.token
      serial++
      this.draft = null
      this.retryOrder = null
      this.setData({
        me: null,
        orders: [],
        people: [],
        analysis: '',
        text: '明天下午临时打扫卫生',
        cert: '',
        name: '',
        skills: '',
        active: null,
        f: { ...form },
        address: '',
        contact: '',
        lat: null,
        lng: null,
        secret: '',
        body: '',
        note: '',
        query: '',
        tab: session.kind === 'user' ? '找服务' : '订单',
        tabs:
          session.kind === 'user'
            ? ['找服务', '订单']
            : ['订单', session.kind === 'lead' ? '团队' : '我的排班', '收入'],
      })
      await this.refresh()
    } catch (e) {
      err(e)
    }
  },
  wxLogin() {
    wx.login({
      success: (r) => this.login({ wxcode: r.code, secret: this.data.secret }),
      fail: err,
    })
  },
  keyLogin() {
    this.login({ secret: this.data.secret })
  },
  async logout() {
    try {
      await call('logout')
    } catch {}
    token = ''
    serial++
    this.setData({ me: null, orders: [], active: null, staff: [], people: [] })
  },
  async role(e) {
    await this.logout()
    await this.login({ role: this.data.roles[+e.detail.value].id })
  },
  async refresh(silent = false) {
    if (!token) return
    const t = token,
      version = (this.fetchVersion = (this.fetchVersion || 0) + 1)
    try {
      const d = await call('view')
      if (t !== token || version !== this.fetchVersion) return
      const f = this.data.f
      if (!f.day && !this.data.me) f.day = d.tomorrow
      const orders = d.orders.map((o) => ({
        ...o,
        uploadable:
          (d.me.kind === 'worker' && o.state === '服务中') ||
          (d.me.kind === 'user' && ['已完成', '售后中', '处理中'].includes(o.state)),
        time: o.deadline ? new Date(o.deadline * 1000).toLocaleString() : '',
        media: o.media.map((m) => ({ ...m, own: m.owner === d.me.id && m.rev === o.rev })),
      }))
      const active = orders.find((o) => o.id === this.data.active?.id) || null
      this.setData({
        ...d,
        orders,
        active,
        f,
        services: Object.keys(d.fees),
        cities: d.cities.filter((x) => x.live).map((x) => x.name),
        staff: d.staff.map((w) => ({ ...w, off: w.rest.join('、') })),
        income: orders.reduce((v, o) => v + o.cents - o.frozen - o.paid, 0),
        frozen: orders.reduce((v, o) => v + o.frozen, 0),
      })
      this.search()
      if (this.data.tab === '找服务') await this.match()
    } catch (e) {
      if (silent !== true) err(e)
    }
  },
  search() {
    const q = this.data.query
    this.setData({
      shown: this.data.orders.filter((o) =>
        [o.name, o.state, o.slot, o.service, o.id].join(' ').includes(q),
      ),
    })
  },
  input(e) {
    const k = e.currentTarget.dataset.k
    this.setData({ [k]: e.detail.value })
    if (k === 'address') this.setData({ lat: null, lng: null })
    if (k === 'query') this.search()
  },
  tab(e) {
    this.retryOrder = null
    this.setData({ tab: e.currentTarget.dataset.v, active: null })
    this.refresh()
  },
  async retry() {
    const o = this.data.active
    this.retryOrder = o
    this.setData({
      tab: '找服务',
      active: null,
      contact: o.contact,
      address: o.address,
      note: o.note,
      lat: o.lat || null,
      lng: o.lng || null,
      analysis: '改派 · 已排除上次员工',
      f: {
        ...this.data.f,
        ...o.prefs,
        mode: '应急',
        day: o.slot.slice(0, 10),
        period: o.slot.slice(10),
        count: 1,
        city: o.city,
        area: o.area,
        service: o.service,
      },
    })
    await this.match()
  },
  async parse() {
    this.retryOrder = null
    const n = ++serial,
      q = this.data.text
    try {
      const r = await call('parse', { text: q })
      if (n !== serial || q !== this.data.text) return
      this.setData({
        f: {
          ...this.data.f,
          day: r.day,
          period: r.period,
          service: r.service,
          mode: r.mode,
          area: r.area || this.data.f.area,
          years: r.years,
          budget: r.budget,
          pet: +r.pet,
          count: 1,
        },
        note: q,
        analysis: r.missing.length
          ? '请补选 ' + r.missing.join('、')
          : '本地模型已解析，请确认条件',
      })
      await this.match()
    } catch (e) {
      err(e)
    }
  },
  choose(e) {
    const { k, source } = e.currentTarget.dataset
    let v = source ? this.data[source][+e.detail.value] : e.detail.value
    if (['budget', 'years', 'count'].includes(k)) v = +v
    if (k === 'pet') v = +v
    if (k === 'step') v = v ? 1 : 7
    if (k === 'mode') this.retryOrder = null
    if (k === 'mode') this.setData({ 'f.count': 1 })
    this.setData({ ['f.' + k]: v })
    this.match()
  },
  urgent() {
    this.retryOrder = null
    this.setData({
      'f.mode': '应急',
      'f.count': 1,
      'f.day': this.data.period ? this.data.today : this.data.tomorrow,
      'f.period': this.data.period || '上午',
      analysis: '最近时段 · 确认后限时邀请',
    })
    this.match()
  },
  async match() {
    const n = ++serial,
      f = this.data.f
    this.setData({ people: [], chosen: null, hint: '请补选服务、日期、时段与用工类型' })
    if (!f.service || !f.mode || !f.day || !f.period) return
    this.setData({ hint: '正在查询档期…' })
    try {
      const list = await call('match', f),
        people = this.retryOrder ? list.filter((w) => w.id !== this.retryOrder.worker) : list
      if (n === serial)
        this.setData({
          people,
          hint: people.length ? '综合距离、经验和评分排序' : '无可约人员，试试其他时间',
        })
    } catch (e) {
      if (n === serial) this.setData({ hint: e.message })
    }
  },
  select(e) {
    this.setData({ chosen: this.data.people[e.currentTarget.dataset.i] })
  },
  locate() {
    wx.chooseLocation({
      success: (p) =>
        this.setData({ address: p.address + p.name, lat: p.latitude, lng: p.longitude }),
      fail: () => ok('可手动填写地址'),
    })
  },
  async book() {
    const { chosen: w, f, address, contact, note, lat, lng } = this.data
    if (!w || this.data.busy) return
    const d = {
      ...f,
      parent: this.retryOrder?.id,
      worker: w.id,
      fee: w.fee,
      address,
      contact,
      note,
      lat: lat || null,
      lng: lng || null,
    }
    const key = JSON.stringify(d)
    if (this.draft?.key !== key) this.draft = { key, nonce: Date.now() + '-' + Math.random() }
    if (
      !(await confirm(
        '确认预约',
        w.name +
          ' · ' +
          f.service +
          ' · ' +
          f.day +
          f.period +
          ' · ' +
          f.count +
          '次 ¥' +
          (w.fee * f.count) / 100 +
          '，接单前可取消',
      ))
    )
      return
    this.setData({ busy: true })
    try {
      await call('book', { ...d, key: this.draft.nonce })
      this.retryOrder = null
      this.draft = null
      this.setData({ tab: '订单', chosen: null })
      await this.refresh()
      ok('预约成功')
    } catch (e) {
      err(e)
    } finally {
      this.setData({ busy: false })
    }
  },
  async open(e) {
    const o = this.data.orders.find((x) => x.id === +e.currentTarget.dataset.id)
    this.setData({ active: o || null, body: '' })
    if (o && o.msgs.length) {
      try {
        await call('read', { id: o.id, last: o.msgs[o.msgs.length - 1].id })
      } catch (e) {
        err(e)
      }
    }
  },
  async save(op, d) {
    if (this.data.busy) return
    this.setData({ busy: true })
    try {
      const r = await call(op, d)
      this.setData({ body: '' })
      await this.refresh()
      if (r.code) wx.showModal({ title: '保存邀请密钥', content: r.code, showCancel: false })
      else ok('已保存')
    } catch (e) {
      err(e)
    } finally {
      this.setData({ busy: false })
    }
  },
  async action(e) {
    const { op, id } = e.currentTarget.dataset,
      o = this.data.active
    if (op !== 'chat' && !(await confirm(op, '确认操作订单 #' + o.id + '？'))) return
    return this.save(op, { id: o.id, rev: o.rev, body: this.data.body, file: id })
  },
  nav() {
    const o = this.data.active
    if (o.lat && o.lng)
      wx.openLocation({
        latitude: o.lat,
        longitude: o.lng,
        name: o.address,
        address: o.address,
        fail: err,
      })
    else
      wx.setClipboardData({
        data: o.city + o.area + o.address,
        success: () => ok('已复制地址，可粘贴至地图'),
      })
  },
  upload() {
    const o = this.data.active
    wx.chooseMedia({
      count: 1,
      mediaType: ['image', 'video'],
      success: (r) => {
        const file = r.tempFiles[0]
        if (file.size > 52428800) return ok('附件超过上限')
        wx.getFileSystemManager().readFile({
          filePath: file.tempFilePath,
          encoding: 'base64',
          success: (v) => this.save('upload', { id: o.id, rev: o.rev, base64: v.data }),
          fail: err,
        })
      },
      fail: err,
    })
  },
  async preview(e) {
    const m = this.data.active.media[e.currentTarget.dataset.i]
    try {
      const bytes = await call('file', { id: m.id }, true),
        path = wx.env.USER_DATA_PATH + '/preview.' + m.mime.split('/')[1]
      wx.getFileSystemManager().writeFileSync(path, bytes)
      wx.previewMedia({
        sources: [{ url: path, type: m.mime.startsWith('video') ? 'video' : 'image' }],
        complete: () => {
          try {
            wx.getFileSystemManager().unlinkSync(path)
          } catch {}
        },
      })
    } catch (e) {
      err(e)
    }
  },
  manage(e) {
    const { op, id, on } = e.currentTarget.dataset,
      d = this.data
    if (op === 'invite')
      return this.save(op, {
        name: d.name,
        skills: d.skills,
        years: +d.years,
        kind: d.kind,
        city: d.city || d.cities[0],
      })
    if (op === 'cert') return this.save(op, { cert: d.cert, expires: d.expires })
    if (op === 'rest')
      return this.save(op, {
        worker: +id,
        day: d.restDay || d.tomorrow,
        period: d.restPeriod || '上午',
        on: +on,
      })
    return this.save(op, { worker: +id, account: String(id), on: +on })
  },
  pick(e) {
    const { k, source } = e.currentTarget.dataset
    this.setData({ [k]: this.data[source][+e.detail.value] })
  },
})
