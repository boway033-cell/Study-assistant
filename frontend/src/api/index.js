import axios from 'axios'

const http = axios.create({ baseURL: '/api', timeout: 60000 })
const repeatedParams = { indexes: null }

// 语义化超时档位：不同接口的合理等待时间差异极大（列表读 60s、AI 生成 6min、批量上传 10min），
// 集中在此定义，新接口按语义取用，避免每处各写一个魔法数字。
export const TIMEOUT = {
  read: 60000,     // 常规读写（默认档，与 axios 实例一致）
  write: 120000,   // 需要落库/落盘的单次写操作
  ai: 360000,      // 单次 AI 生成（写作、去 AI 味、绘图）
  longAi: 600000,  // 多阶段 AI 生成（多文献综述、Word 去 AI 味）
  upload: 600000,  // 批量上传与解析入库
}

// 乐观重试：仅对幂等的读请求生效，且只重试一次。本地服务重启或短暂繁忙时
// 少一次失败往返，对写请求一律不重试（避免重复提交）。
const RETRYABLE_STATUS = new Set([429, 502, 503, 504])
const SAFE_METHODS = new Set(['get', 'head'])

const normalizeError = (err) => {
  const detail = err.response?.data?.detail
  const status = err.response?.status
  let msg
  if (Array.isArray(detail)) {
    msg = detail.map(item => item?.msg || item?.message || String(item)).join('；')
  } else if (detail && typeof detail === 'object') {
    // 对象详情只取白名单字段，绝不整体 stringify 上屏
    const picked = detail.msg || detail.message || (typeof detail.detail === 'string' ? detail.detail : undefined)
    msg = picked || '请求失败，请稍后重试'
  } else {
    msg = detail || err.message || '请求失败，请稍后重试'
  }
  const error = new Error(msg)
  // 无响应（断网/服务未启动）同样可重试；429/5xx 可重试。
  error.retryable = !status || status >= 500 || status === 429
  if (status) error.status = status
  return error
}

// 统一错误提示 + 幂等读请求的单次重试
http.interceptors.response.use(
  (res) => res.data,
  async (err) => {
    const config = err.config || {}
    const status = err.response?.status
    const method = (config.method || 'get').toLowerCase()
    const canRetry = config.retry !== false
      && !config.__retried
      && SAFE_METHODS.has(method)
      && !config.signal?.aborted
      && (!err.response || RETRYABLE_STATUS.has(status))
    if (canRetry) {
      config.__retried = true
      await new Promise(resolve => setTimeout(resolve, 300))
      if (!config.signal?.aborted) return http.request(config)
    }
    return Promise.reject(normalizeError(err))
  }
)

export default http

// 通用请求适配层：不同形态的接口（普通读写 / AI 长任务 / 表单上传 / 重复参数）
// 统一从这里取用，保证超时、参数序列化与错误规范化的行为一致。
const repeated = { paramsSerializer: repeatedParams }
export const api = {
  get: (url, params, config = {}) => http.get(url, { params, ...repeated, ...config }),
  post: (url, data, config = {}) => http.post(url, data, config),
  put: (url, data, config = {}) => http.put(url, data, config),
  patch: (url, data, config = {}) => http.patch(url, data, config),
  del: (url, config = {}) => http.delete(url, config),
  // AI 长任务：POST + 长超时（写作生成、去 AI 味、综述）
  task: (url, data, timeout = TIMEOUT.ai) => http.post(url, data, { timeout }),
  // 表单上传：multipart + 超长超时（批量导入、Word 处理）
  upload: (url, form, timeout = TIMEOUT.upload) => http.post(url, form, { timeout }),
}

export const subscribeTask = (taskId, onUpdate, options = {}) => new Promise((resolve, reject) => {
  let source = null
  let pollTimer = null
  let settled = false
  let polling = false
  let lastTask = null
  let failures = 0
  const maxWaitMs = options.maxWaitMs ?? 12 * 60 * 60 * 1000
  const deadline = setTimeout(() => fail(new Error('任务运行时间过长，请在任务中心检查状态')), maxWaitMs)
  const terminal = task => ['done', 'failed', 'cancelled'].includes(task?.status)
  const cleanup = () => {
    source?.close()
    source = null
    clearTimeout(pollTimer)
    clearTimeout(deadline)
    options.signal?.removeEventListener('abort', abort)
  }
  const finish = (task) => {
    if (settled) return
    settled = true
    cleanup()
    resolve(task)
  }
  const fail = (error) => {
    if (settled) return
    settled = true
    cleanup()
    reject(error)
  }
  const publish = (task) => {
    if (settled) return
    lastTask = task
    failures = 0
    onUpdate?.(task)
    if (terminal(task)) finish(task)
  }
  const poll = async () => {
    if (settled || options.signal?.aborted) return
    try {
      publish(await http.get(`/tasks/${encodeURIComponent(taskId)}`, {
        timeout: 5000, retry: false, signal: options.signal,
      }))
    } catch (error) {
      if (settled) return
      if (error.status === 404) return fail(new Error('找不到该任务，请打开任务中心查看最新记录。'))
      if (error.status && !error.retryable) return fail(error)
      failures += 1
      if (failures === 1) {
        onUpdate?.({
          ...(lastTask || { task_id: taskId, status: 'pending', progress: 0 }),
          message: '与后台断开，正在重连…',
        })
      }
    }
    if (!settled) pollTimer = setTimeout(poll, Math.min(8000, 1800 * (1 + failures)))
  }
  const startPolling = () => {
    if (settled || polling) return
    polling = true
    source?.close()
    source = null
    poll()
  }
  const abort = () => fail(new DOMException('已停止跟踪任务', 'AbortError'))
  options.signal?.addEventListener('abort', abort, { once: true })
  if (options.signal?.aborted) return abort()

  source = new EventSource(`/api/tasks/${encodeURIComponent(taskId)}/events`)
  source.onmessage = event => {
    try { publish(JSON.parse(event.data)) } catch { startPolling() }
  }
  source.addEventListener('timeout', startPolling)
  source.onerror = startPolling
})

// ===== 书籍 =====
export const listBooks = (params, config = {}) => http.get('/books', { ...config, params, paramsSerializer: repeatedParams })
export const reorderBooks = (bookIds, shelfId = null) => http.put('/books/order', { book_ids: bookIds, shelf_id: shelfId })
export const getKnowledgeBaseHealth = (config = {}) => http.get('/books/health', config)
export const repairKnowledgeBaseHealth = (issueIds) => http.post('/books/health/repair', { issue_ids: issueIds })
export const getBook = (id, config = {}) => http.get(`/books/${id}`, { ...config })
export const createDemoBook = () => http.post('/books/demo')
export const uploadBook = (file) => {
  const form = new FormData()
  form.append('file', file)
  return http.post('/books/upload', form, { timeout: TIMEOUT.write })
}
export const uploadBookBatch = (files) => {
  const form = new FormData()
  for (const f of files) form.append('files', f)
  return http.post('/books/upload-batch', form, { timeout: TIMEOUT.upload })
}
export const deleteBook = (id) => http.delete(`/books/${id}`)
export const reparseBook = (id) => http.post(`/books/${id}/reparse`)
export const renameBook = (id, title) => http.patch(`/books/${id}`, { title })
export const searchBooks = (params) => http.get('/search', { params })
export const getTask = (id) => http.get(`/tasks/${id}`)
export const listTasks = (params = {}, config = {}) => api.get('/tasks', params, config)
export const cancelTask = (id) => http.post(`/tasks/${id}/cancel`)
export const retryTask = (id) => http.post(`/tasks/${id}/retry`)

// ===== 原文定位 =====
export const getChunkOriginal = (bookId, chunkId, config = {}) => http.get(`/books/${bookId}/chunk/${chunkId}`, { ...config })
export const getPageText = (bookId, pageNo) => http.get(`/books/${bookId}/page/${pageNo}`)
export const bookFileUrl = (bookId) => `/api/books/${bookId}/file`
export const renderedBookFileUrl = (bookId) => `/api/books/${bookId}/rendered-file`
export const getBookDocument = (bookId) => http.get(`/books/${bookId}/document`)
export const renameChapter = (id, title) => http.patch(`/chapters/${id}`, { title })
export const getTocReview = (bookId) => http.get(`/books/${bookId}/toc-review`)
export const rebuildBookToc = (bookId) => http.post(`/books/${bookId}/toc-rebuild`)
export const autoRepairToc = (bookId, apply = false) => http.post(`/books/${bookId}/toc-auto-repair`, { apply })
export const replaceBookToc = (bookId, items, note) => http.put(`/books/${bookId}/toc`, { items, note })
export const listTocRevisions = (bookId) => http.get(`/books/${bookId}/toc-revisions`)
export const restoreTocRevision = (bookId, revisionId) => http.post(`/books/${bookId}/toc-revisions/${revisionId}/restore`)
export const getArchiveProfile = (bookId) => http.get(`/books/${bookId}/archive`)
export const updateArchiveProfile = (bookId, data) => http.patch(`/books/${bookId}/archive`, data)
export const getSourceMap = (bookId) => http.get(`/books/${bookId}/source-map`)

// ===== 理解与深度发现 =====
export const startArgumentMap = (bookId, focus = '') => http.post('/sensemaking/reading', { book_id: bookId, focus })
export const estimateFullReading = bookId => http.get('/sensemaking/reading/estimate', { params: { book_id: bookId } })
export const startConceptDiscovery = (bookIds, concept) => http.post('/sensemaking/discovery', { book_ids: bookIds, concept })
export const listSensemakingArtifacts = (params = {}) => http.get('/sensemaking/artifacts', { params })
export const getSensemakingArtifact = (id) => http.get(`/sensemaking/artifacts/${id}`)
export const submitUnderstandingAttempt = (id, nodeId, response) => http.post(
  `/sensemaking/artifacts/${id}/attempts`, { node_id: nodeId, response }, { timeout: TIMEOUT.ai })
export const listUnderstandingAttempts = (id) => http.get(`/sensemaking/artifacts/${id}/attempts`)
export const reviewDiscoveryCard = (id, discoveryId, status, note = '', remainingDoubt = '', triggerRef = null) => http.patch(
  `/sensemaking/artifacts/${id}/discoveries/${discoveryId}`, { status, note, remaining_doubt: remainingDoubt, trigger_ref: triggerRef })
export const reviewArgumentNode = (id, nodeId, status, note = '', remainingDoubt = '', triggerRef = null) => http.patch(
  `/sensemaking/artifacts/${id}/nodes/${nodeId}`, { status, note, remaining_doubt: remainingDoubt, trigger_ref: triggerRef })
export const listSensemakingRevisions = id => http.get(`/sensemaking/artifacts/${id}/revisions`)
export const generateFullTextInterpretation = (id, question, mode) => http.post(
  `/sensemaking/artifacts/${id}/interpretations`, { question, mode }, { timeout: TIMEOUT.ai })
export const listFullTextInterpretations = id => http.get(`/sensemaking/artifacts/${id}/interpretations`)
export const coachArgumentNode = (id, nodeId, mode) => http.post(
  `/sensemaking/artifacts/${id}/nodes/${nodeId}/coach`, { mode }, { timeout: TIMEOUT.ai })

// ===== 问答 =====
export const chatStream = async (body, onEvent, options = {}) => {
  const resp = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal: options.signal,
  })
  if (!resp.ok) {
    const detail = await resp.json().catch(() => null)
    throw new Error(detail?.detail || '请求失败')
  }
  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    // SSE 事件以空行分隔
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop()
    for (const block of blocks) {
      const lines = block.split('\n')
      let event = 'message'
      const dataLines = []
      for (const line of lines) {
        if (line.startsWith('event:')) event = line.slice(6).trim()
        else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
      }
      if (dataLines.length) {
        try { onEvent(event, JSON.parse(dataLines.join('\n'))) } catch { /* ignore */ }
      }
    }
  }
}
export const chatHistory = (params, config = {}) => http.get('/chat/history', { ...config, params })
export const getChat = (id, config = {}) => http.get(`/chat/${id}`, { ...config })
export const deleteChat = (id) => http.delete(`/chat/${id}`)
export const chatMetrics = (window) => http.get('/chat/metrics', { params: { window } })

// ===== 题目 =====
export const listQuizzes = (params) => http.get('/quizzes', { params })
export const attemptQuiz = (id, answer) => http.post(`/quizzes/${id}/attempt`, { user_answer: answer })
export const selfGrade = (id, correct) => http.post(`/quizzes/${id}/self-grade`, { is_correct: correct })
export const wrongQuizzes = (params) => http.get('/quizzes/wrong', { params })
export const importQuizzes = (data) => http.post('/quizzes/batch-import', data)
export const generateQuizzes = (bookId, data) => http.post(`/books/${bookId}/generate-quizzes`, data || {})
export const clearBookQuizzes = (bookId) => http.delete(`/books/${bookId}/quizzes`)
export const deepAnalyze = (bookId) => http.post(`/books/${bookId}/deep-analyze`)
export const getBookDeep = (bookId) => http.get(`/books/${bookId}/deep`)
export const classifyBook = (bookId) => http.post(`/books/${bookId}/classify`)
export const classifyAllBooks = () => http.post('/books/classify-all')
export const setBookCategory = (bookId, category) => http.patch(`/books/${bookId}/category`, { category })

// ===== 标签 =====
export const listTags = () => http.get('/tags')
export const createTag = (data) => http.post('/tags', data)
export const getBookTags = (bookId) => http.get(`/books/${bookId}/tags`)
export const addBookTags = (bookId, data) => http.post(`/books/${bookId}/tags`, data)
export const removeBookTag = (bookId, tagId) => http.delete(`/books/${bookId}/tags/${tagId}`)

// ===== 虚拟书架 =====
export const listShelves = () => http.get('/shelves')
export const shelfExportUrl = (shelfId) => `/api/shelves/${shelfId}/export`
export const createShelf = (data) => http.post('/shelves', data)
export const updateShelf = (id, data) => http.patch(`/shelves/${id}`, data)
export const deleteShelf = (id) => http.delete(`/shelves/${id}`)
export const putShelfBooks = (id, bookIds, mode = 'add') => http.put(`/shelves/${id}/books`, { book_ids: bookIds, mode })
export const removeShelfBook = (id, bookId) => http.delete(`/shelves/${id}/books/${bookId}`)

// ===== 书架 / 项目助手 =====
export const listAssistantProjects = () => http.get('/assistant/projects')
export const createAssistantProject = data => http.post('/assistant/projects', data)
export const updateAssistantProject = (id, data) => http.patch(`/assistant/projects/${id}`, data)
export const deleteAssistantProject = id => http.delete(`/assistant/projects/${id}`)
export const getAssistantStatus = (scopeType, scopeId, config = {}) => http.get('/assistant/status', { ...config, params: { scope_type: scopeType, scope_id: scopeId } })
export const getAssistantConnections = (scopeType, scopeId, config = {}) => http.get('/assistant/connections', { ...config, params: { scope_type: scopeType, scope_id: scopeId } })
export const estimateAssistantPrepare = (scopeType, scopeId) => http.get('/assistant/prepare/estimate', { params: { scope_type: scopeType, scope_id: scopeId } })
export const prepareAssistant = (scopeType, scopeId, bookIds) => http.post('/assistant/prepare', {
  scope_type: scopeType, scope_id: scopeId, book_ids: bookIds, acknowledged: true,
})
export const listAssistantMemories = (scopeType, scopeId, config = {}) => http.get('/assistant/memories', { ...config, params: { scope_type: scopeType, scope_id: scopeId } })
export const createAssistantMemory = data => http.post('/assistant/memories', data)
export const updateAssistantMemory = (id, data) => http.patch(`/assistant/memories/${id}`, data)
export const deleteAssistantMemory = id => http.delete(`/assistant/memories/${id}`)
export const createResearchSnapshot = data => http.post('/assistant/research/snapshots', data)
export const listResearchSnapshots = (scopeType, scopeId) => http.get('/assistant/research/snapshots', { params: { scope_type: scopeType, scope_id: scopeId } })
export const getResearchSnapshotDiff = (id, scopeType, scopeId) => http.get(`/assistant/research/snapshots/${id}/diff`, { params: { scope_type: scopeType, scope_id: scopeId } })
export const listResearchItems = (scopeType, scopeId) => http.get('/assistant/research/items', { params: { scope_type: scopeType, scope_id: scopeId } })
export const createResearchItem = data => http.post('/assistant/research/items', data)
export const updateResearchItem = (id, data) => http.patch(`/assistant/research/items/${id}`, data)
export const addResearchEvidence = (id, data) => http.post(`/assistant/research/items/${id}/evidence`, data)
export const listResearchRevisions = (id, scopeType, scopeId) => http.get(`/assistant/research/items/${id}/revisions`, { params: { scope_type: scopeType, scope_id: scopeId } })
export const previewResearchConcepts = data => http.post('/assistant/research/concepts/preview', data)
export const analyzeResearchConcepts = data => http.post('/assistant/research/concepts/analyze', data)
export const listResearchConceptCards = (scopeType, scopeId, snapshotId) => http.get('/assistant/research/concepts/cards', { params: { scope_type: scopeType, scope_id: scopeId, snapshot_id: snapshotId } })
export const mergeResearchConcept = (id, data) => http.patch(`/assistant/research/concepts/${id}/merge`, data)
export const alignResearchConcepts = data => http.post('/assistant/research/concepts/align', data)
export const reviewResearchAlignment = (id, data) => http.patch(`/assistant/research/concepts/alignments/${id}`, data)
export const previewResearchCounterevidence = data => http.post('/assistant/research/counterevidence/preview', data)
export const searchResearchCounterevidence = data => http.post('/assistant/research/counterevidence/search', data)
export const listResearchCounterevidence = (id, scopeType, scopeId) => http.get(`/assistant/research/items/${id}/counterevidence`, { params: { scope_type: scopeType, scope_id: scopeId } })
export const acceptResearchCounterevidence = (id, data) => http.post(`/assistant/research/counterevidence/${id}/accept`, data)
export const saveResearchRivals = (id, data) => http.put(`/assistant/research/items/${id}/rivals`, data)
export const previewResearchReadingTasks = data => http.post('/assistant/research/reading-tasks/preview', data)
export const generateResearchReadingTasks = data => http.post('/assistant/research/reading-tasks/generate', data)
export const listResearchReadingTasks = (id, scopeType, scopeId) => http.get(`/assistant/research/items/${id}/reading-tasks`, { params: { scope_type: scopeType, scope_id: scopeId } })
export const saveResearchReadingOutcome = (id, data) => http.post(`/assistant/research/reading-tasks/${id}/outcome`, data)
export const previewResearchCoach = data => http.post('/assistant/research/coach/preview', data)
export const startResearchCoach = data => http.post('/assistant/research/coach/question', data)
export const listResearchCoachTurns = (id, scopeType, scopeId) => http.get(`/assistant/research/items/${id}/coach-turns`, { params: { scope_type: scopeType, scope_id: scopeId } })
export const previewResearchCoachFeedback = (id, scopeType, scopeId, answerLength) => http.get(`/assistant/research/coach/${id}/feedback-preview`, { params: { scope_type: scopeType, scope_id: scopeId, answer_length: answerLength } })
export const answerResearchCoach = (id, data) => http.post(`/assistant/research/coach/${id}/answer`, data)

// ===== 统计 =====
export const getKnowledgeBaseInsights = (days = 30) => http.get('/stats/knowledge-base', { params: { days } })

// ===== 知识树 =====
export const getKnowledgeTree = (bookIds = []) => http.get('/knowledge/tree', {
  params: bookIds.length ? { book_ids: bookIds } : {}, paramsSerializer: repeatedParams,
})
export const createKnowledgeNode = (data) => http.post('/knowledge/nodes', data)
export const updateKnowledgeNode = (id, data) => http.patch(`/knowledge/nodes/${id}`, data)
export const deleteKnowledgeNode = (id) => http.delete(`/knowledge/nodes/${id}`)
export const moveKnowledgeNode = (id, parentId) => http.post(`/knowledge/nodes/${id}/move`, { parent_id: parentId })
export const getKnowledgeSource = (id) => http.get(`/knowledge/nodes/${id}/source`)
export const getNodeAnnotations = (id) => http.get(`/knowledge/nodes/${id}/annotations`)
export const importKnowledgeChapters = (data) => http.post('/knowledge/import-chapters', data)
export const aiGenerateKnowledge = (data) => http.post('/knowledge/ai-generate', data)
export const expandKnowledgeNode = (nodeId) => http.post('/knowledge/nodes/expand', { node_id: nodeId })
export const applyKnowledgeSuggestions = (nodeId, suggestions) => http.post(`/knowledge/nodes/${nodeId}/apply-suggestions`, { suggestions })
export const batchDeleteKnowledge = (nodeIds) => http.post('/knowledge/batch-delete', { node_ids: nodeIds })
export const reviewKnowledgeNote = (nodeId) => http.post(`/knowledge/nodes/${nodeId}/review-note`)
export const listKnowledgeNotes = (bookIds, q = '') => http.get('/knowledge/notes', {
  params: { book_ids: bookIds, q: q || undefined }, paramsSerializer: repeatedParams,
})
export const listKnowledgeRecords = (params = {}) => http.get('/knowledge/records', { params, paramsSerializer: repeatedParams })
export const promoteAnnotation = (annotationId) => http.post(`/knowledge/annotations/${annotationId}/promote`)
export const createKnowledgeNote = (data) => http.post('/knowledge/notes', data)
export const getKnowledgeNote = (id) => http.get(`/knowledge/notes/${id}`)
export const updateKnowledgeNote = (id, data) => http.patch(`/knowledge/notes/${id}`, data)
export const deleteKnowledgeNote = (id) => http.delete(`/knowledge/notes/${id}`)
export const addKnowledgeNoteToTree = (id, parentId = null) => http.post(`/knowledge/notes/${id}/add-to-tree`, null, { params: { parent_id: parentId } })
export const createEvidenceCard = (data) => http.post('/knowledge/evidence-cards', data)
export const getEvidenceCard = (id) => http.get(`/knowledge/evidence-cards/${id}`)
export const updateEvidenceCard = (id, data) => http.patch(`/knowledge/evidence-cards/${id}`, data)
export const deleteEvidenceCard = (id) => http.delete(`/knowledge/evidence-cards/${id}`)

// ===== PDF 标注 =====
export const listAnnotations = (bookId, params) => http.get(`/books/${bookId}/annotations`, { params })
export const createAnnotation = (bookId, data) => http.post(`/books/${bookId}/annotations`, data)
export const updateAnnotation = (id, data) => http.patch(`/annotations/${id}`, data)
export const deleteAnnotation = (id) => http.delete(`/annotations/${id}`)
export const repairAnnotation = (id) => http.post(`/annotations/${id}/repair`)
export const auditAnnotations = (bookId) => http.get(`/books/${bookId}/annotations/audit`)
export const getPdfTextLayer = (bookId, page, generate = true) => http.get(`/books/${bookId}/pdf-text-layer/${page}`, { params: { generate } })

// ===== AI 增强（可选，无 Key 时后端返回友好错误）=====
export const aiExplain = (data) => http.post('/ai/explain', data)
export const aiSummarize = (data) => http.post('/ai/summarize', data)
export const aiPageImage = (data) => http.post('/ai/page-image', data)
export const previewStudyPlan = (data) => http.post('/study/overview/plan', data, { timeout: 75000 })
export const getLibraryBackup = () => http.get('/settings/library-backup')
export const createLibraryBackup = () => http.post('/settings/library-backup', null, { timeout: 30 * 60 * 1000 })
export const libraryBackupDownloadUrl = '/api/settings/library-backup/download'
export const getContinueWork = (scopeType, scopeId) => http.get('/stats/continue', { params: { scope_type: scopeType, scope_id: scopeId } })
export const studyOverview = (data) => http.post('/study/overview', data)
export const estimateStudyOverview = (data) => http.post('/study/overview/estimate', data)
export const studyReports = (page = 1, pageSize = 20) => http.get('/study/reports', { params: { page, page_size: pageSize } })
export const updateStudyReportClaims = (id, claims, paragraphRevision) =>
  http.patch('/study/reports/' + id + '/claims', { claims, paragraph_revision: paragraphRevision })
export const checkStudyClaim = (id, data) => http.post('/study/reports/' + id + '/claims/check', data, { timeout: 75000 })
export const depositStudyReport = (id, data = {}) => http.post(`/study/reports/${id}/deposit`, data)
export const getStudyReport = (id) => http.get(`/study/reports/${id}`)
export const estimateStudyReportAudit = (id) => http.post(`/study/reports/${id}/audit/estimate`)
export const auditStudyReport = (id, data) => http.post(`/study/reports/${id}/audit`, data)
export const deleteStudyReport = (id) => http.delete(`/study/reports/${id}`)
export const studyTrainStart = (data) => http.post('/study/train/start', data)
export const studyTrainAsk = (data) => http.post('/study/train/ask', data)
export const studyTrainEnd = (data) => http.post('/study/train/end', data)

// ===== 设置 =====
export const getSettings = () => http.get('/settings')
export const updateSettings = (data) => http.put('/settings', data)
export const listCompatibleProviders = () => http.get('/settings/providers')
export const saveCompatibleProvider = (data) => http.post('/settings/providers', data)
export const deleteCompatibleProvider = (id) => http.delete(`/settings/providers/${id}`)
export const probeCompatibleProvider = (id) => http.post(`/settings/providers/${id}/probe`)
export const updateProviderRouting = (data) => http.put('/settings/providers/routing', data)
export const getProviderUsage = () => http.get('/settings/providers/usage')
export const getDiagnostics = () => http.get('/settings/diagnostics')
export const getAiPriceRates = () => http.get('/settings/ai-price-rates')
export const updateAiPriceRate = (data) => http.put('/settings/ai-price-rates', data)
export const getAiDefaultBudget = () => http.get('/settings/ai-default-budget')
export const updateAiDefaultBudget = (data) => http.put('/settings/ai-default-budget', data)
export const listProviderModels = (id) => http.get(`/settings/providers/${id}/models`)
export const discoverProviderModels = (data) => http.post('/settings/providers/models/discover', data)
export const getStorageUsage = () => http.get('/settings/storage')
export const getCapacityStatus = () => http.get('/settings/capacity')
export const cleanupStorage = (categories) => http.post('/settings/storage/cleanup', { categories })

// ===== 文献汇报与合法全文获取 =====
export const generatePresentation = (data) => http.post('/presentations/generate', data)
export const searchPresentationSources = (data) => http.post('/presentations/search', data, { timeout: 90000 })
export const createPresentationOutline = (data) => http.post('/presentations/outline', data)
export const updatePresentationOutline = (id, slides) => http.patch(`/presentations/${id}/outline`, { slides })
export const renderPresentation = (id, data) => http.post(`/presentations/${id}/render`, data)
export const listPresentations = (bookId, params = {}) => http.get('/presentations', { params: { ...params, ...(bookId ? { book_id: bookId } : {}) } })
export const getPresentation = (id) => http.get(`/presentations/${id}`)
export const presentationDownloadUrl = (id) => `/api/presentations/${id}/download`
export const presentationPreviewUrl = (id, slideNo) => `/api/presentations/${id}/preview/${slideNo}`
// ===== 写作实验室 =====
export const listWritingProfiles = () => http.get('/writing/profiles')
export const getWritingProfile = (id) => http.get(`/writing/profiles/${id}`)
export const createWritingProfile = (data) => http.post('/writing/profiles', data)
export const refineWritingProfile = (id, data) => http.post(`/writing/profiles/${id}/refine`, data)
export const deleteWritingProfile = (id) => http.delete(`/writing/profiles/${id}`)
export const imitateWriting = (id, data) => http.post(`/writing/profiles/${id}/imitate`, data, { timeout: TIMEOUT.ai })
export const listWritingSources = (params = {}) => http.get('/writing/sources', { params, paramsSerializer: repeatedParams })
export const searchLiterature = (data) => http.post('/literature/search', data, { timeout: TIMEOUT.write })
export const createLiteratureReview = (data) => http.post('/writing/literature-review', data, { timeout: TIMEOUT.longAi })
export const cleanAiToneText = (data) => http.post('/writing/clean-text', data, { timeout: TIMEOUT.ai })
export const cleanAiToneDocx = (file, profileId) => { const form=new FormData(); form.append('file',file); if(profileId) form.append('profile_id',profileId); return http.post('/writing/clean-docx',form,{timeout:TIMEOUT.longAi}) }
export const listWritingOutputs = (params = {}) => http.get('/writing/outputs', { params })
export const promoteStudyReport = (id) => http.post(`/writing/outputs/from-study-report/${id}`)
export const getWritingOutput = (id) => http.get(`/writing/outputs/${id}`)
export const updateWritingOutput = (id, data) => http.patch(`/writing/outputs/${id}`, data)
export const reviewWritingOutput = (id, acceptedIndexes) => http.post(`/writing/outputs/${id}/review`, { accepted_indexes: acceptedIndexes })
export const writingOutputDownloadUrl = (id) => `/api/writing/outputs/${id}/download`
export const getLiteratureConfig = () => http.get('/literature/config')
export const updateLiteratureConfig = (data) => http.put('/literature/config', data)
export const resolveLiterature = (data) => http.post('/literature/resolve', data, { timeout: 90000 })
export const importOpenAccess = (data) => http.post('/literature/import', data, { timeout: 180000 })
export const openLibraryHandoff = (data) => http.post('/literature/library-handoff', data)
export const openBrowserHandoff = (data) => http.post('/literature/browser-handoff', data)
export const listLiteratureAttempts = () => http.get('/literature/attempts')
export const listLiteratureResources = (bookId) => http.get(`/literature/books/${bookId}/resources`)
export const createLiteratureResource = (bookId, data) => http.post(`/literature/books/${bookId}/resources`, data)
export const updateLiteratureResource = (id, data) => http.patch(`/literature/resources/${id}`, data)
export const deleteLiteratureResource = (id) => http.delete(`/literature/resources/${id}`)

// ===== 知识图谱 =====
export const getGraph = (bookIds) => http.get('/graph', {
  params: { book_ids: bookIds }, paramsSerializer: repeatedParams,
})
export const getConceptSources = (name, bookIds) => http.get(`/graph/concept/${encodeURIComponent(name)}/sources`, {
  params: { book_ids: bookIds }, paramsSerializer: repeatedParams,
})


// ===== 数据健康 =====
export const getHealthData = () => http.get('/health/data')
export const getChatEval = () => http.get('/chat/eval')

// ===== AI 绘图 =====
export const drawGenerate = (data) => http.post('/draw/generate', data, { timeout: 120000 })
export const drawModify = (data) => http.post('/draw/modify', data, { timeout: 120000 })
export const drawListSessions = () => http.get('/draw/sessions')
export const drawGetSession = (sid) => http.get(`/draw/sessions/${sid}`)
export const drawDeleteSession = (sid) => http.delete(`/draw/sessions/${sid}`)
