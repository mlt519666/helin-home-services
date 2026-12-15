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
  minutes: 120,
  week: '12345',
  until: '',
  monthly: 0,
  start: '',
}
Page({
  data: {
    text: '明天下午临时打扫卫生',
    tab: '找服务',
    preferences: ['综合推荐', '距离优先', '经验优先', '口碑优先', '熟悉优先'],
    authKinds: ['user', 'worker', 'lead'],
    authNames: ['顾客', '员工', '机构负责人'],
    authIndex: 0,
    remember: true,
    signup: false,
    username: '',
    password: '',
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
        template: cfg.template,
      })
      const saved = wx.getStorageSync?.('helin.session.' + root())
      if (saved) {
        token = saved
        try {
          const actor = await call('who')
          await this.login(null, { kind: actor.kind, token: saved })
        } catch {
          token = ''
          wx.removeStorageSync?.('helin.session.' + root())
        }
      }
    } catch (e) {
      err(e)
    }
  },
  onShow() {
    if (token && this.data.me) this.refresh()
    clearInterval(this.poll)
    this.poll = setInterval(() => {
      if (token && !this.data.busy && ['订单', '消息', '应急大厅'].includes(this.data.tab))
        this.data.active ? this.since() : this.refresh(true)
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
  rememberDevice(e) {
    this.setData({ remember: e.detail.value })
  },
  async login(d, existing) {
    try {
      const session = existing || (await call('login', d))
      if (session.kind === 'admin') throw Error('平台管理员请使用网页后台')
      token = session.token
      if (d?.remember) wx.setStorageSync?.('helin.session.' + root(), token)
      else if (!existing) wx.removeStorageSync?.('helin.session.' + root())
      serial++
      this.draft = null
      this.proof = null
      this.retryOrder = null
      this.setData({
        me: null,
        orders: [],
        people: [],
        suggestions: [],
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
        visible: false,
        password: '',
        username: '',
        signup: false,
        body: '',
        payMonth: '',
        note: '',
        query: '',
        tab: session.kind === 'user' ? '找服务' : '订单',
        tabs:
          session.kind === 'user'
            ? ['找服务', '订单', '消息', '应急大厅']
            : [
                '订单',
                session.kind === 'lead' ? '团队' : '我的排班',
                '收入',
                '消息',
                ...(session.kind === 'worker' ? ['应急大厅'] : []),
              ],
      })
      await this.refresh()
    } catch (e) {
      err(e)
    }
  },
  reveal() {
    this.setData({ visible: !this.data.visible })
  },
  toggleAuth() {
    this.setData({ visible: false, signup: !this.data.signup, secret: '', password: '' })
  },
  chooseAuth(e) {
    this.setData({ authIndex: +e.detail.value, secret: '' })
  },
  async signIn() {
    if (this.data.busy) return
    this.setData({ busy: true })
    const d = {
      username: this.data.username,
      remember: this.data.remember,
      password: this.data.password,
      kind: this.data.authKinds[this.data.authIndex],
    }
    try {
      if (this.data.signup) {
        await call('register', { ...d, secret: this.data.secret })
        this.setData({ signup: false, secret: '' })
      }
      await this.login(d)
    } catch (e) {
      err(e)
    } finally {
      this.setData({ busy: false })
    }
  },
  subscribe() {
    const id = this.data.active.id,
      t = this.data.template
    wx.requestSubscribeMessage({
      tmplIds: [t],
      success: (r) => {
        if (r[t] !== 'accept') return ok('未授权提醒')
        wx.login({ success: (x) => this.save('subscribe', { id, wxcode: x.code }), fail: err })
      },
      fail: err,
    })
  },
  wechatLogin() {
    wx.login({
      success: async (r) => {
        try {
          const session = await call('wxLogin', { wxcode: r.code, remember: this.data.remember })
          await this.login({ remember: this.data.remember }, session)
        } catch (e) {
          err(e)
        }
      },
      fail: err,
    })
  },
  async rushAction(e) {
    const { id, op } = e.currentTarget.dataset
    if (
      await confirm(
        '应急大厅',
        { withdraw: '撤回这个呼叫？', claim: '确认抢单并接单？', decline: '拒绝本次邀请？' }[op],
      )
    )
      await this.save(op, { id: +id })
  },
  sendPicture() {
    const id = this.data.active.id
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      success: (r) => {
        const f = r.tempFiles[0]
        if (f.size > 5242880) return ok('请选择 5 MB 以内的图片')
        wx.getFileSystemManager().readFile({
          filePath: f.tempFilePath,
          encoding: 'base64',
          success: (v) => this.save('chatImage', { id, base64: v.data }),
          fail: err,
        })
      },
      fail: err,
    })
  },
  bindAccount() {
    wx.login({ success: (r) => this.save('wxBind', { wxcode: r.code }), fail: err })
  },
  async logout() {
    try {
      await call('logout')
    } catch {}
    token = ''
    serial++
    wx.removeStorageSync?.('helin.session.' + root())
    this.team = []
    this.setData({
      current: 0,
      teamQuery: '',
      me: null,
      orders: [],
      active: null,
      staff: [],
      people: [],
    })
  },
  teamChunk(rows, index = 0, q = '') {
    const filtered = rows.filter((w) => [w.name, w.city, w.skills].join(' ').includes(q))
    const pages = Math.max(1, Math.ceil(filtered.length / 8))
    const current = Math.min(pages - 1, Math.max(0, index))
    return { staff: filtered.slice(current * 8, current * 8 + 8), current, pages }
  },
  teamPage(e) {
    const delta = Number(e.currentTarget.dataset.delta)
    this.setData(
      this.teamChunk(this.team || [], delta ? this.data.current + delta : 0, this.data.teamQuery),
    )
  },
  async refresh(silent = false) {
    if (!token) return
    const t = token,
      version = (this.fetchVersion = (this.fetchVersion || 0) + 1)
    try {
      if (
        silent === true &&
        this.data.version &&
        (await call('version')).version === this.data.version
      )
        return
      const d = await call('view')
      if (t !== token || version !== this.fetchVersion) return
      if (
        silent === true &&
        d.me.kind === 'worker' &&
        d.calls.some((x) => !(this.data.calls || []).some((old) => old.id === x.id))
      )
        ok('收到新呼叫，请查看应急大厅')
      const f = this.data.f
      if (!f.day && !this.data.me) f.day = d.tomorrow
      const orders = d.orders.map((o) => ({
        ...o,
        uploadable:
          (d.me.kind === 'worker' && o.state === '服务中') ||
          (d.me.kind === 'user' && ['已完成', '售后中', '处理中', '已办结'].includes(o.state)),
        time: o.deadline ? new Date(o.deadline * 1000).toLocaleString() : '',
        media: o.media.map((m) => ({ ...m, own: m.owner === d.me.id && m.rev === o.rev })),
      }))
      const ym = this.data.payMonth || d.today.slice(0, 7)
      const items = orders.filter((o) => o.arrangement.starts.startsWith(ym))
      const cal = []
      const [year, month] = ym.split('-').map(Number)
      if (d.me.kind === 'worker') {
        for (let j = 0; j < (new Date(year, month - 1, 1).getDay() + 6) % 7; j++)
          cal.push({ id: 'pad' + j })
        for (let j = 1; j <= new Date(year, month, 0).getDate(); j++) {
          const dt = ym + '-' + String(j).padStart(2, '0')
          const jobs = items.filter(
            (o) =>
              o.arrangement.starts.startsWith(dt) &&
              !['已取消', '已拒单', '已超时'].includes(o.state),
          )
          const shift = d.staff[0].shifts.find((x) => x.start.startsWith(dt))
          cal.push({
            id: dt,
            n: j,
            txt: jobs.length
              ? jobs.length + ' 单'
              : shift?.status || (d.staff[0].rest.some((t) => t.startsWith(dt)) ? '休息' : ''),
            amount: jobs.reduce((n, o) => n + o.cents, 0),
          })
        }
      }
      this.team = d.staff.map((w) => ({
        ...w,
        off: w.rest.join('、'),
        shifts: w.shifts.filter((s) => s.start.startsWith(ym)),
      }))
      const chunk = this.teamChunk(this.team, this.data.current, this.data.teamQuery)
      const active = orders.find((o) => o.id === this.data.active?.id) || null
      this.setData({
        ...d,
        calls: d.calls.map((r) => ({
          ...r,
          end: new Date(r.deadline * 1000).toLocaleTimeString(),
        })),
        cal,
        monthNet: items.reduce((n, o) => n + o.cents, 0),
        monthOrders: items,
        orders,
        active,
        f,
        services: Object.keys(d.fees),
        cities: d.cities.filter((x) => x.live).map((x) => x.name),
        ...chunk,
        statuses: ['出勤', '请假', '缺勤', '排班'],
        payMonth: this.data.payMonth || d.today.slice(0, 7),
        income: orders.reduce((v, o) => v + o.cents - o.frozen - o.paid, 0),
        frozen: orders.reduce((v, o) => v + o.frozen, 0),
      })
      this.search()
      if (this.data.tab === '找服务') await this.match()
    } catch (e) {
      if (silent !== true) err(e)
    }
  },
  dayOpen(e) {
    const v = e.currentTarget.dataset.v
    if (v) this.setData({ query: v, tab: '订单', active: null }, () => this.search())
  },
  search() {
    const q = this.data.query
    this.setData({
      inbox: this.data.orders
        .filter((o) => o.msgs.length)
        .map((o) => ({ ...o, lastMessage: o.msgs[o.msgs.length - 1] }))
        .sort(
          (a, b) => Number(!!b.unread) - Number(!!a.unread) || b.lastMessage.id - a.lastMessage.id,
        )
        .filter((o) => [o.name, o.service, o.lastMessage.body, o.id].join(' ').includes(q)),
      shown: this.data.orders.filter((o) =>
        [o.name, o.state, o.slot, o.service, o.id].join(' ').includes(q),
      ),
    })
  },
  input(e) {
    const k = e.currentTarget.dataset.k
    this.setData({ [k]: e.detail.value })
    if (k === 'address') this.setData({ lat: null, lng: null })
    if (k === 'payMonth') this.refresh()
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
  chooseSuggestion(e) {
    this.setData({ 'f.service': e.currentTarget.dataset.service, analysis: '已选服务，请核对时间' })
    this.match()
  },
  async parse(event) {
    this.retryOrder = null
    const n = ++serial,
      q = this.data.text
    try {
      const r = await call('parse', {
        text: q,
        context: event?.currentTarget?.dataset?.follow ? this.data.f : null,
      })
      if (n !== serial || q !== this.data.text) return
      this.setData({ suggestions: r.suggestions || [] })
      if (r.shortQuery) {
        const city = r.city || this.data.f.city
        this.setData({
          f: {
            ...this.data.f,
            service: r.service,
            city,
            area:
              r.area ||
              (city === this.data.f.city ? this.data.f.area : this.data.regions[city]?.[0]),
          },
          analysis: '请选择服务，沿用当前筛选条件',
          note: q,
        })
        return await this.match()
      }
      this.setData({
        f: {
          ...this.data.f,
          day: r.day,
          period: r.period,
          service: r.service,
          mode: r.mode,
          city: r.city ?? this.data.f.city,
          area: r.missing.includes('唯一区域')
            ? ''
            : r.area ||
              (r.city && r.city !== this.data.f.city
                ? this.data.regions[r.city]?.[0]
                : this.data.f.area) ||
              '',
          years: r.years,
          budget: r.budget,
          pet: +r.pet,
          count: r.count,
          step: r.step,
          start: r.start,
          minutes: r.minutes,
          monthly: r.monthly || 0,
          priority: r.priority,
          minStars: r.minStars,
          maxKm: r.maxKm,
          until: '',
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
    let v =
      source === 'districts'
        ? this.data.regions[this.data.f.city][+e.detail.value]
        : source
          ? this.data[source][+e.detail.value]
          : e.detail.value
    if (['budget', 'years', 'count', 'monthly', 'minutes', 'minStars', 'maxKm'].includes(k)) v = +v
    if (k === 'city') this.setData({ 'f.area': this.data.regions[v]?.[0] || '' })
    if (k === 'period') this.setData({ 'f.start': '' })
    if (k === 'mode') this.setData({ 'f.monthly': 0, 'f.until': '' })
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
      'f.until': '',
      'f.monthly': 0,
      'f.start': '',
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
    this.setData({
      people: [],
      alternatives: [],
      chosen: null,
      hint: '请补选服务、日期、时段与用工类型',
    })
    if (!f.area || !f.city || !f.service || !f.mode || !f.day || !f.period) return
    this.setData({ hint: '正在查询档期…' })
    try {
      const list = await call('match', {
          ...f,
          lat: this.data.lat ?? null,
          lng: this.data.lng ?? null,
        }),
        people = this.retryOrder ? list.filter((w) => w.id !== this.retryOrder.worker) : list
      const alternatives = people.length ? [] : await call('alternatives', f)
      if (n === serial)
        this.setData({
          alternatives,
          people,
          hint: people.length ? '综合距离、经验和评分排序' : '无可约人员，试试其他时间',
        })
    } catch (e) {
      if (n === serial) this.setData({ hint: e.message })
    }
  },
  alternate(e) {
    const x = this.data.alternatives[e.currentTarget.dataset.i]
    this.setData({ 'f.day': x.day, 'f.period': x.period, 'f.start': '' })
    this.match()
  },
  select(e) {
    this.setData({ chosen: this.data.people[e.currentTarget.dataset.i] })
  },
  locate() {
    wx.chooseLocation({
      success: (p) => {
        this.setData({ address: p.address + p.name, lat: p.latitude, lng: p.longitude })
        this.match()
      },
      fail: () => ok('可手动填写地址'),
    })
  },
  async book(e) {
    const rush = !!e?.currentTarget?.dataset?.rush
    const { chosen: w, f, address, contact, note, lat, lng } = this.data
    if (!w || this.data.busy) return
    const d = {
      ...f,
      parent: this.retryOrder?.id,
      worker: w.id,
      fee: w.fee,
      quote: w.windows,
      address,
      contact,
      note,
      lat: lat ?? null,
      lng: lng ?? null,
    }
    const key = JSON.stringify(d)
    if (this.draft?.key !== key) this.draft = { key, nonce: Date.now() + '-' + Math.random() }
    if (
      !(await confirm(
        '确认预约',
        (rush ? '附近多人呼叫，首位接单即锁定' : w.name) +
          ' · ' +
          f.service +
          ' · ' +
          f.day +
          f.period +
          ' · ' +
          w.times.length +
          '次 ¥' +
          (w.fee * w.times.length) / 100 +
          '，接单前可取消',
      ))
    )
      return
    this.setData({ busy: true })
    try {
      await call(rush ? 'broadcast' : 'book', { ...d, key: this.draft.nonce })
      this.retryOrder = null
      this.draft = null
      this.proof = null
      this.setData({ tab: rush ? '应急大厅' : '订单', chosen: null })
      await this.refresh()
      ok(rush ? '已发出呼叫' : '预约成功')
    } catch (e) {
      err(e)
    } finally {
      this.setData({ busy: false })
    }
  },
  async since() {
    const o = this.data.active,
      t = token
    if (!o) return
    const after = o.msgs.length ? o.msgs[o.msgs.length - 1].id : 0
    try {
      const r = await call('since', { id: o.id, after })
      if (t !== token || o !== this.data.active || this.data.busy) return
      if (o.rev !== r.rev) return this.refresh(true)
      if (r.messages.length) {
        this.setData({ 'active.msgs': o.msgs.concat(r.messages) })
        await call('read', { id: o.id, last: r.messages[r.messages.length - 1].id })
      }
    } catch {}
  },
  async open(e) {
    const o = this.data.orders.find((x) => x.id === +e.currentTarget.dataset.id)
    this.setData({ active: o || null, body: o?.draft || '', category: '', request: '' })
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
  rate() {
    this.save('rate', {
      id: this.data.active.id,
      stars: +this.data.stars || 5,
      comment: this.data.body,
    })
  },
  async action(e) {
    const { op, id } = e.currentTarget.dataset,
      o = this.data.active
    if (op !== 'chat' && !(await confirm(op, '确认操作订单 #' + o.id + '？'))) return
    return this.save(op, {
      id: o.id,
      rev: o.rev,
      body: this.data.body,
      file: id,
      category: this.data.category || '服务质量',
      request: this.data.request || '协商处理',
      key: Date.now() + '-' + Math.random(),
    })
  },
  nav() {
    const o = this.data.active
    if (typeof o.lat === 'number' && typeof o.lng === 'number')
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
  async parts(file, o) {
    const fs = wx.getFileSystemManager(),
      total = Math.ceil(file.size / 524288)
    this.setData({ busy: true, progress: 0 })
    try {
      const key = await new Promise((resolve, reject) =>
        fs.getFileInfo({
          filePath: file.tempFilePath,
          digestAlgorithm: 'sha1',
          success: (r) => resolve(r.digest),
          fail: reject,
        }),
      )
      for (let index = 0; index < total; index++) {
        const base64 = await new Promise((resolve, reject) =>
          fs.readFile({
            filePath: file.tempFilePath,
            encoding: 'base64',
            position: index * 524288,
            length: Math.min(524288, file.size - index * 524288),
            success: (r) => resolve(r.data),
            fail: reject,
          }),
        )
        const r = await call('chunk', { id: o.id, rev: o.rev, key, index, total, base64 })
        this.setData({ progress: Math.round((100 * (index + 1)) / total) })
        if (r.complete) break
      }
      await this.refresh()
    } catch (e) {
      err(e)
    } finally {
      this.setData({ busy: false, progress: 0 })
    }
  },
  upload() {
    const o = this.data.active
    wx.chooseMedia({
      count: 1,
      mediaType: ['image', 'video'],
      success: (r) => {
        const file = r.tempFiles[0]
        if (file.size > 52428800) return ok('附件超过上限')
        if (file.size > 524288) return this.parts(file, o)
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
    const mid = +e.currentTarget.dataset.mid,
      m = mid ? { id: mid, mime: 'image/jpeg' } : this.data.active.media[e.currentTarget.dataset.i]
    try {
      const bytes = await call(mid ? 'chatFile' : 'file', { id: m.id }, true),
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
  async work(e) {
    const { op, id } = e.currentTarget.dataset,
      w = this.data.staff.find((w) => w.id === +id)
    if (op === 'precheck') return this.save(op, { worker: w.id, rev: w.rev })
    if (op === 'proof') {
      try {
        const x = await call(op, { worker: w.id }),
          path = wx.env.USER_DATA_PATH + '/proof.' + x.mime.split('/')[1]
        wx.getFileSystemManager().writeFileSync(path, x.base64, 'base64')
        wx.previewImage({
          urls: [path],
          complete: () => {
            try {
              wx.getFileSystemManager().unlinkSync(path)
            } catch {}
          },
        })
      } catch (e) {
        err(e)
      }
      return
    }
    if (op === 'plan') {
      const d = this.data
      if (!(await confirm('生成排班', '将按合同重建未确认的班次'))) return
      return this.save(op, {
        worker: w.id,
        rev: w.contract.rev || 0,
        first: d.first || d.today,
        last: d.last || d.tomorrow,
        starts: d.starts || '09:00',
        ends: d.ends || '18:00',
        week: d.week || '12345',
        salary: Math.round(+d.salary * 100),
        trial: +d.trial || 0,
        trialRate: +d.trialRate || 100,
        overtime: Math.round(+d.overtime * 100) || 0,
      })
    }
    if (op === 'wages')
      return this.save(op, {
        worker: w.id,
        month: this.data.payMonth || this.data.today.slice(0, 7),
        state: '草稿',
        rev: 0,
      })
    const s = w.shifts.find((s) => s.id === +e.currentTarget.dataset.shift)
    const status = ['出勤', '请假', '缺勤', '排班'][+e.detail.value]
    if (await confirm('考勤登记', s.start + ' ' + status))
      return this.save('attendance', {
        id: s.id,
        rev: s.rev,
        status,
        extra: +this.data.extra || 0,
        ...(this.data.actual ? { actual: +this.data.actual } : {}),
      })
  },
  certPhoto() {
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      success: (r) =>
        wx.getFileSystemManager().readFile({
          filePath: r.tempFiles[0].tempFilePath,
          encoding: 'base64',
          success: (v) => {
            this.proof = v.data
            ok('已选择凭证')
          },
          fail: err,
        }),
      fail: err,
    })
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
    if (op === 'cert')
      return this.save(op, { cert: d.cert, expires: d.expires, base64: this.proof || '' })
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
