const path = require('node:path'),
  assert = require('node:assert/strict')
const { wxmlToJs, wxssToJs } = require('miniprogram-compiler')
const cwd = path.resolve('mini')
for (const compile of [wxmlToJs, wxssToJs]) {
  const src = compile(cwd)
  assert(src.length > 100)
  console.log('compiled', src.length)
  if (compile === wxssToJs) continue
  const fn = new Function('global', 'window', src)({}, {})
  const render = fn('pages/home/index.' + (compile === wxmlToJs ? 'wxml' : 'wxss'))
  assert.equal(typeof render, 'function')
  console.log(compile.name, 'compiled', src.length)
  if (compile === wxmlToJs) {
    for (const tab of ['找服务', '订单', '团队', '我的排班', '收入']) {
      const tree = render({
        me: { kind: tab === '找服务' ? 'user' : 'worker' },
        tab,
        tabs: [tab],
        f: {},
        staff: [{}],
        roles: [],
        shown: [],
        cities: [],
        people: [],
      })
      assert(tree.children.length)
      console.log(tab, tree.children.length)
    }
  }
}
