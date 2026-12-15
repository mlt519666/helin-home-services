const { chromium } = require('playwright-core')
;(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME })
  const p = await b.newPage({ viewport: { width: 1440, height: 940 } })
  p.setDefaultTimeout(5000)
  const errors = []
  p.on('pageerror', (e) => {
    console.error(e)
    errors.push(e)
  })
  p.on('response', (r) => {
    if (r.status() >= 400) console.log(r.url(), r.status())
  })
  const click = (name, root = p) => root.getByRole('button', { name, exact: true }).first().click()
  const shot = async (name) => {
    await p.mouse.move(0, 0)
    await p.locator('#toast').waitFor({ state: 'hidden' })
    await p.waitForTimeout(150)
    for (let i = 0; i < 3; i++) {
      try {
        await p.screenshot({ path: 'docs/' + name + '.png', fullPage: true })
        break
      } catch (e) {
        if (i === 2 || e.syscall !== 'open') throw e
        await p.waitForTimeout(350)
      }
    }
    console.log(name)
  }
  const role = async (v) => {
    if (await p.locator('#logout').count()) {
      await p.click('#logout')
      await p.waitForURL('http://127.0.0.1:8777/')
    }
    const kind = /^\d+$/.test(v) ? 'worker' : v
    await p.selectOption('select[name=kind]', kind)
    await p.fill('input[name=username]', 'demo_' + v)
    await p.fill('input[name=password]', process.env.HELIN_QA_PASSWORD)
    await p.click('#enter')
    await p.waitForURL(
      'http://127.0.0.1:8777/' +
        { user: 'customer', worker: 'worker', lead: 'agency', admin: 'admin' }[kind],
    )
    await p.waitForFunction(
      (v) =>
        !!window.document.querySelector('main article,main .panel,main .metrics,main .scroll') &&
        data.me.id === v &&
        !busy,
      v,
    )
  }
  const dlg = p.locator('dialog')
  try {
    await p.goto('http://127.0.0.1:8777/admin')
    if (!p.url().endsWith('8777/')) throw Error('private route')
    if (await p.locator('#invite').isVisible()) throw Error('login invitation field')

    await shot('login')
    await p.click('#signUp')
    await p.selectOption('[name=kind]', 'worker')
    await shot('register')
    await p.fill('[name=password]', '123456')
    await p.click('.eye')
    if ((await p.getAttribute('[name=password]', 'type')) !== 'text') throw Error('eye')
    await p.click('.eye')
    if ((await p.getAttribute('[name=password]', 'type')) !== 'password') throw Error('mask')
    await p.click('#signIn')
    await role('user')
    await p.waitForSelector('.cards article')
    await click('AI 解析')
    await p.waitForSelector('.cards article')
    await shot('home')
    await p.setViewportSize({ width: 1150, height: 721 })
    await click('查看详情')
    await p.screenshot({ path: 'docs/profile.png' })
    if (
      (await p.locator('.dossier').evaluate((e) => getComputedStyle(e).borderTopColor)) !==
      'rgb(17, 17, 17)'
    )
      throw Error('profile border')

    await click('关闭')
    await p.setViewportSize({ width: 390, height: 844 })
    await shot('mobile')
    if (await p.evaluate(() => document.documentElement.scrollWidth > 390)) throw Error('overflow')
    await click('预约')
    await p.screenshot({ path: 'docs/confirm.png' })
    if (await dlg.evaluate((e) => e.scrollWidth > e.clientWidth + 1)) throw Error('dialog overflow')

    await click('确认并发单')
    await p.waitForSelector('.scroll')
    await shot('customer')
    await role('1')
    await p.setViewportSize({ width: 1150, height: 721 })
    await click('我的排班与工资')
    await p.waitForSelector('.personalDay')
    await shot('worker-month')
    await click('排班资质')
    await p.waitForSelector('.tiles')
    await shot('worker-tools')
    await p.setViewportSize({ width: 390, height: 844 })
    await click('订单管理')
    await shot('worker')
    async function action(x) {
      await click(x)
      await click('确认' + x, dlg)
      await p.waitForFunction(() => !busy && !document.querySelector('dialog').open)
    }
    for (const x of ['接单', '到达', '开工']) await action(x)
    await click('完工')
    await p.setInputFiles('dialog input[data-upload]', 'tests/sample.png')
    await p.waitForSelector('dialog [data-cmd^="file:"]')
    await p.setInputFiles('dialog input[data-upload]', 'tests/playback.mp4')
    await p
      .waitForSelector('dialog [data-cmd^="file:"]:nth-of-type(2)', { timeout: 1000 })
      .catch(() => {})
    await p.waitForFunction(
      () => document.querySelectorAll('dialog [data-cmd^="file:"]').length === 2,
    )
    await shot('evidence')
    await click('完工', dlg)
    await p.fill('dialog input[name=body]', '已完成日常保洁')
    await click('确认完工', dlg)
    await p.waitForFunction(() => !busy)
    await p.setViewportSize({ width: 1440, height: 940 })
    await role('admin')
    await shot('overview')
    for (const [name, file] of [
      ['排班薪资', 'roster'],
      ['经营分析', 'insights'],
      ['分佣明细', 'commission'],
      ['退款中心', 'returns'],
    ]) {
      await click(name)
      await p.waitForFunction(() => !busy)
      await shot(file)
      if (file === 'roster') {
        await click('工资试算')
        await p.waitForSelector('dialog[open]')
        await shot('salary')
        await click('关闭')
      }
    }
    for (const [tab, file] of [
      ['员工资质', 'staff'],
      ['城市服务', 'cities'],
      ['账号管理', 'accounts'],
      ['系统设置', 'settings'],
      ['订单管理', 'orders'],
      ['材料审核', 'review'],
    ]) {
      await click(tab)
      await p.waitForFunction(() => !busy)
      await shot(file)
      if (file === 'staff') {
        await click('下一页')
        await p.waitForFunction(() => pageIndex === 1)
        await p.fill('[name=teamQuery]', '上海')
        await click('筛选')
        await p.waitForFunction(
          () => pageIndex === 0 && document.querySelectorAll('.tiles article').length === 12,
        )
      }
      if (file === 'cities') {
        await p.fill('[name=catalogSearch]', '冰箱')
        await click('查找')
        await p.waitForFunction(
          () => document.querySelectorAll('[data-cmd^="price:"]').length === 1,
        )
      }
    }
    await click('详情')
    await p.locator('dialog [data-cmd^="file:"]').first().click()
    await p.waitForSelector('#preview img')
    await shot('inspect')
    await dlg.locator('[data-cmd^="file:"]').filter({ hasText: '视频' }).first().click()
    await p.waitForSelector('#preview video')
    await p.locator('#preview video').evaluate(async (v) => {
      v.muted = true
      await v.play()
    })
    await p.waitForFunction(() => document.querySelector('#preview video').currentTime > 0.2)
    await p.locator('#preview video').evaluate((v) => v.pause())
    await shot('video-review')
    await click('关闭')
    await action('通过')
    await role('lead')
    await shot('lead')
    await click('团队员工')
    await shot('team')
    await role('user')
    await click('我的订单')
    await click('申诉')
    await p.fill('dialog input[name=body]', '请复查')
    await click('确认申诉', dlg)
    await p.waitForFunction(() => !busy)
    await role('admin')
    await click('售后维权')
    await shot('appeal')
    await action('受理')
    await click('办结')
    await p.fill('dialog input[name=body]', '协商部分退费')
    await p.fill('dialog input[name=refund]', '10')
    await click('确认办结', dlg)
    await p.waitForFunction(() => !busy)
    await click('退款中心')
    await p.waitForFunction(() => !busy)
    await shot('refund-history')
    await click('收入对账')
    await shot('finance')
    await p.getByText('冲正', { exact: true }).first().waitFor()
    await click('操作日志')
    await shot('audit')
    const ready = () => p.waitForFunction(() => !busy)
    await click('退款中心')
    await ready()
    await click('成功回执')
    await click('确认', dlg)
    await ready()
    await p.waitForFunction(() => data.orders.find((x) => x.id === 1).returns[0].state === '已退款')
    await click('分佣明细')
    await ready()
    await click('调整费率')
    await dlg.locator('[name=agency]').fill('1350')
    await click('确认', dlg)
    await ready()
    await p.waitForFunction(() => data.policy.some((x) => x.agency === 1350))
    await click('排班薪资')
    await ready()
    await p.locator('button.shift.scheduled').first().click()
    await dlg.locator('[name=actual]').fill('420')
    await click('确认', dlg)
    await ready()
    await p.waitForFunction(() => data.staff.find((x) => x.id === 4).shifts[0].actual === 420)
    await role('user')
    await p.fill('.search input', '下周二下午三点临时打扫卫生，两小时，预算两百元')
    await click('AI 解析')
    await ready()
    await p.fill('.search input', '改到后天上午十点，有猫')
    await click('补充上一轮条件')
    await ready()
    await p.waitForFunction(
      () =>
        form.start === '10:00' &&
        form.pet === 1 &&
        form.budget === 200 &&
        form.service === '日常保洁',
    )
    await shot('ai-dialogue')
    await p.setViewportSize({ width: 1150, height: 800 })
    await p.click('.directory summary')
    await p.selectOption('[name=category]', '家电清洁')
    await p.screenshot({ path: 'docs/catalog.png' })
    await p.fill('[name=keyword]', '冰箱')
    await p.click('.options button')
    await ready()
    await p.selectOption('[name=city]', '上海')
    await ready()
    await p.waitForFunction(() => form.area === '浦东新区' && form.service === '冰箱清洗')
    await p.fill('.search input', '上海徐汇区明天下午三点临时洗空调，预算三百元')
    await click('AI 解析')
    await ready()
    await p.waitForFunction(
      () => form.service === '空调清洗' && form.area === '徐汇区' && people.length > 0,
    )
    await shot('cross-city')
    await p.fill('.search input', '厨房')
    await p.waitForSelector('.suggestions button')
    await click('AI 解析')
    await ready()
    await p.waitForFunction(
      () => form.service === '厨房除油' && form.area === '徐汇区' && people.length > 0,
    )
    await p.getByRole('button', { name: '厨房除油 · ¥139', exact: true }).waitFor()
    await shot('fuzzy')
    await p.fill('.search input', '冷气')
    await p.waitForFunction(() =>
      document.querySelector('.suggestions').innerText.includes('空调清洗'),
    )
    await p.click('.suggestions button')
    await ready()
    await p.waitForFunction(() => form.service === '空调清洗')
    await click('换个需求示例')
    await click('AI 解析')
    await ready()
    await p.waitForFunction(
      () => form.city === '上海' && form.area === '浦东新区' && people.length > 0,
    )
    await click('呼叫附近人员')
    await click('确认呼叫')
    await p.waitForSelector('[data-end]')
    await shot('dispatch')
    await click('撤回呼叫')
    await ready()
    await click('消息中心')
    await ready()
    await shot('inbox')
    await p.locator('.conversation').first().click()
    await p.setInputFiles('dialog input[data-chat]', 'tests/sample.png')
    await p.waitForSelector('dialog [data-cmd^="chatFile:"]')
    await click('查看图片', dlg)
    await p.waitForSelector('#preview img')
    await click('关闭')
    await p.goto('http://127.0.0.1:8777/admin')
    if (!p.url().endsWith('/customer')) throw Error('role guard')
    const cookies = await p.context().cookies()
    if (!cookies.some((c) => c.expires > Date.now() / 1000 + 29 * 86400)) throw Error('remember')
    await p.goto('http://127.0.0.1:8777/')
    await p.waitForURL('**/customer')
    await p.waitForSelector('.cards article')
    if (!cookies.some((c) => c.httpOnly && c.sameSite === 'Strict')) throw Error('cookie')
    await p.click('#logout')
    await p.waitForURL('http://127.0.0.1:8777/')
    await p.click('#signUp')
    await p.fill('[name=username]', 'fresh_customer')
    await p.fill('[name=password]', '123456')
    await p.click('#enter')
    await p.waitForURL('**/customer')
    await click('我的订单')
    await p.getByText('暂无记录', { exact: true }).first().waitFor()
    if (await p.locator('#role').count()) throw Error('role switch still mounted')
    if (errors.length) throw errors[0]
    console.log('PASS')
  } catch (e) {
    console.log((await p.locator('body').innerText()).slice(-500))
    throw e
  } finally {
    await b.close()
  }
})()
