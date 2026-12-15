const $ = (s) => document.querySelector(s),
  form = $('#account')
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
const reveal = eye(form.password)
let signup = false
function mode(v) {
  reveal(false)
  signup = v
  $('#signUp').classList.toggle('selected', v)
  $('#signIn').classList.toggle('selected', !v)
  $('#heading').textContent = v ? '创建账号' : '欢迎回来'
  $('#enter').textContent = v ? '注册并登录' : '登录'
  $('#invite').hidden = !v
  form.secret.required = v && form.kind.value !== 'user'
  form.password.autocomplete = v ? 'new-password' : 'current-password'
  $('#help').textContent = v
    ? '顾客可直接注册。受邀账号需填写与身份匹配的邀请码。'
    : '首次使用请先注册。员工及管理人员需使用邀请。'
  $('#note').textContent = ''
}
$('#signUp').onclick = () => mode(true)
$('#signIn').onclick = () => mode(false)
form.kind.onchange = () => mode(signup)
const [kind, code] = location.hash.slice(1).split(':')
if (code && ['user', 'worker', 'lead', 'admin'].includes(kind)) {
  history.replaceState(null, '', '/')
  form.kind.value = kind
  form.secret.value = code
  mode(true)
  $('#help').textContent = '已载入一次性邀请，请设置自己的用户名和密码。'
}
async function request(op, data) {
  const r = await fetch('/api/' + op, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Helin-Web': '1' },
    body: JSON.stringify(data),
  })
  const j = await r.json()
  if (!r.ok) throw Error(j.error || '暂时无法登录')
  return j
}
if (!code)
  request('who', {})
    .then((user) => {
      if (!signup && !form.username.value && !form.password.value)
        location.replace(
          { user: '/customer', worker: '/worker', admin: '/admin', lead: '/agency' }[user.kind],
        )
    })
    .catch(() => {})
for (const b of document.querySelectorAll('[data-trial]'))
  b.onclick = async () => {
    const buttons = document.querySelectorAll('[data-trial]')
    buttons.forEach((x) => (x.disabled = true))
    $('#note').textContent = '正在准备独立体验区…'
    try {
      const user = await request('trial', {
        actor: b.dataset.trial,
        remember: form.remember.checked,
      })
      location.replace(user.path)
    } catch (e) {
      $('#note').textContent = e.message
      buttons.forEach((x) => (x.disabled = false))
    }
  }
form.onsubmit = async (e) => {
  e.preventDefault()
  $('#enter').disabled = true
  const d = Object.fromEntries(new FormData(form))
  d.remember = form.remember.checked
  $('#note').textContent = '正在验证…'
  try {
    if (signup) {
      await request('register', d)
      mode(false)
      form.secret.value = ''
    }
    delete d.secret
    const user = await request('login', d)
    form.reset()
    location.replace(user.path)
  } catch (e) {
    $('#note').textContent = e.message
  } finally {
    $('#enter').disabled = false
  }
}
