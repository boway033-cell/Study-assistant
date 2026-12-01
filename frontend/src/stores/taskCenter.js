import { reactive } from 'vue'
import { listTasks } from '../api'
import { isActiveTask } from '../utils/taskDestination'

export const taskCenter = reactive({
  items: [],
  activeCount: 0,
  loading: false,
  initialized: false,
  lastUpdated: null,
  connectionError: false,
})

let timer = null
let requestInFlight = null

export async function refreshTasks() {
  if (requestInFlight) return requestInFlight
  taskCenter.loading = true
  requestInFlight = listTasks({ limit: 30 })
    .then((result) => {
      taskCenter.items = result.items || []
      taskCenter.activeCount = result.active_count ?? taskCenter.items.filter(isActiveTask).length
      taskCenter.initialized = true
      taskCenter.lastUpdated = new Date()
      taskCenter.connectionError = false
    })
    .catch(() => { taskCenter.connectionError = true })
    .finally(() => {
      taskCenter.loading = false
      requestInFlight = null
    })
  return requestInFlight
}

export function startTaskPolling() {
  if (timer) return
  refreshTasks()
  // 单个轻量请求、最多 30 行；页面不可见时不轮询。
  timer = window.setInterval(() => {
    if (document.visibilityState === 'visible') refreshTasks()
  }, 8000)
  document.addEventListener('visibilitychange', refreshWhenVisible)
}

function refreshWhenVisible() {
  if (document.visibilityState === 'visible') refreshTasks()
}

export function stopTaskPolling() {
  if (timer) window.clearInterval(timer)
  timer = null
  document.removeEventListener('visibilitychange', refreshWhenVisible)
}

export function notifyTaskSubmitted() {
  return refreshTasksAfterChange()
}

export async function refreshTasksAfterChange() {
  if (requestInFlight) await requestInFlight
  return refreshTasks()
}
