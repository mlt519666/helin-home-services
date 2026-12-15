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
    await p.screenshot({ path: 'docs/' + name + '.png', fullPage: true })
    console.log(name)
  }
  const role = async (v) => {
    await p.selectOption('#role', v)
    await p.waitForFunction((v) => data.me.id === v && !busy, v)
  }
  const dlg = p.locator('dialog')
  try {
    await p.goto('http://127.0.0.1:8777')
    await p.waitForSelector('.cards article')
    await click('AI 解析')
    await p.waitForSelector('.cards article')
    await shot('home')
    await p.setViewportSize({ width: 390, height: 844 })
    await shot('mobile')
    if (await p.evaluate(() => document.documentElement.scrollWidth > 390)) throw Error('overflow')
    await click('预约')
    await shot('confirm')
    await click('确认并发单')
    await p.waitForSelector('.scroll')
    await shot('customer')
    await role('1')
    await click('订单管理')
    await shot('worker')
    async function action(x) {
      await click(x)
      await click('确认' + x, dlg)
      await p.waitForFunction(() => !busy && !document.querySelector('dialog').open)
    }
    for (const x of ['接单', '到达', '开工']) await action(x)
    await click('完工')
    await p.setInputFiles('dialog input[type=file]', 'tests/sample.png')
    await p.waitForSelector('dialog [data-cmd^="file:"]')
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
    }
    await click('详情')
    await p.locator('dialog [data-cmd^="file:"]').first().click()
    await p.waitForSelector('#preview img')
    await shot('inspect')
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
    if (errors.length) throw errors[0]
    console.log('PASS')
  } catch (e) {
    console.log((await p.locator('body').innerText()).slice(-500))
    throw e
  } finally {
    await b.close()
  }
})()
