const native = window.chrome.webview
const status = document.querySelector('#status')
const actions = document.querySelector('#actions')
const recovery = document.querySelector('#recovery')
const help = document.querySelector('#help')
const create = document.querySelector('#new-library')
const backup = document.querySelector('#import-backup')
const profilePath = document.querySelector('#profile-path')

native.addEventListener('message', ({ data }) => {
  actions.hidden = !['choices', 'connection-error'].includes(data.state)
  help.hidden = actions.hidden
  recovery.hidden = !['error', 'connection-error'].includes(data.state)
  create.textContent = data.hasLibrary ? '打开桌面资料库' : '开始使用'
  backup.hidden = data.hasLibrary
  profilePath.hidden = !data.alternateProfile
  profilePath.textContent = data.alternateProfile ? '资料目录 ' + data.alternateProfile : ''
  const messages = {
    choices: '请选择要使用的资料库。',
    launching: '正在启动本地资料库…',
    restoring: '正在校验并导入备份，请保持窗口开启…',
    connecting: '正在检查本机 Web 版…',
    'workspace-starting': '正在打开现有学习助手…',
    'connection-error': data.text,
    error: '启动遇到问题。' + (data.text || ''),
  }
  status.textContent = messages[data.state]
})

for (const [id, action] of Object.entries({
  'open-workspace': 'workspace',
  'new-library': 'start',
  'import-backup': 'import',
  retry: 'prepare',
  logs: 'logs',
})) {
  document.getElementById(id).addEventListener('click', () => {
    if (action !== 'logs') {
      actions.hidden = true
      recovery.hidden = true
    }
    native.postMessage(action)
  })
}

document.querySelector('#connect-form').addEventListener('submit', event => {
  event.preventDefault()
  native.postMessage('connect:' + document.querySelector('#web-port').value)
})

native.postMessage('prepare')
