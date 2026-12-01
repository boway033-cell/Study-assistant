const writingTasks = new Set(['imitate', 'literature-review', 'clean-text', 'clean-docx'])
const deckTasks = new Set(['deck', 'deck_outline', 'deck_render'])
const researchTasks = new Set([
  'research_concept', 'research_alignment', 'research_counter', 'research_reading_plan',
  'research_coach_question', 'research_coach_feedback',
])

export const isActiveTask = task => ['pending', 'running', 'cancelling'].includes(task.status)
export const isImportTask = task => ['import', 'reimport'].includes(task.name)

export function taskDestination(task) {
  const { name, book_id: bookId, result, status, task_id: taskId } = task
  const active = isActiveTask(task)

  if (writingTasks.has(name)) {
    if (result?.output_id) return { path: '/writing', query: { outputId: result.output_id } }
    if (status === 'done') return { path: '/writing', query: { tab: 'outputs' } }
    return { path: '/writing', query: { tab: name.startsWith('clean-') ? 'clean' : 'generate' } }
  }
  if (name === 'writing_dna') {
    return { path: '/writing', query: { tab: 'dna', profileId: result?.profile_id } }
  }
  if (deckTasks.has(name)) {
    return { path: '/literature-workbench', query: { bookId, tab: 'records', deckId: result?.deck_id } }
  }
  if (name === 'study-audit') {
    return { path: '/study', query: { reportId: result?.report_id, auditTaskId: active ? taskId : undefined } }
  }
  if (name === 'study' || name === 'study-overview') {
    return { path: '/study', query: { reportId: result?.report_id, taskId: active && !result?.report_id ? taskId : undefined } }
  }
  if (researchTasks.has(name)) {
    const query = { archive: '1' }
    if (result?.scope_type === 'project') query.projectId = result.scope_id
    if (result?.scope_type === 'shelf') query.shelfId = result.scope_id
    return { path: '/chat', query }
  }
  if (name === 'understanding' || name === 'discovery') return { path: '/sensemaking', query: { bookId } }
  if (name === 'assistant_reading') return { path: '/chat' }
  if (name === 'knowledge-ai' || name === 'knowledge-expand') return { path: '/knowledge' }
  if (name === 'quizzes') return { path: '/quiz' }
  if (isImportTask(task) && status !== 'done') return { path: '/library', query: { bookId } }
  if (bookId) {
    const query = name === 'deep' ? { mode: 'deep' } : name === 'toc-rebuild' ? { toc: 'review' } : {}
    return { path: `/reader/${bookId}`, query }
  }
  return null
}
