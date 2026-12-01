import assert from 'node:assert/strict'
import test from 'node:test'

import { taskDestination } from '../src/utils/taskDestination.js'

test('writing outputs take precedence over the source book', () => {
  for (const name of ['imitate', 'literature-review', 'clean-text', 'clean-docx']) {
    assert.deepEqual(taskDestination({ name, book_id: 12, status: 'done', result: { output_id: 37 } }), {
      path: '/writing', query: { outputId: 37 },
    })
  }
  assert.deepEqual(taskDestination({ name: 'clean-docx', book_id: 12, status: 'failed' }), {
    path: '/writing', query: { tab: 'clean' },
  })
  assert.deepEqual(taskDestination({ name: 'writing_dna', status: 'done', result: { profile_id: 9 } }), {
    path: '/writing', query: { tab: 'dna', profileId: 9 },
  })
})

test('presentation and research tasks carry their saved result IDs', () => {
  assert.deepEqual(taskDestination({ name: 'deck_outline', book_id: 12, status: 'done', result: { deck_id: 4 } }), {
    path: '/literature-workbench', query: { bookId: 12, tab: 'records', deckId: 4 },
  })
  assert.deepEqual(taskDestination({ name: 'study-audit', task_id: 'a', status: 'cancelling', result: { report_id: 5 } }), {
    path: '/study', query: { reportId: 5, auditTaskId: 'a' },
  })
})

test('an incomplete import opens the library while a completed import opens the reader', () => {
  assert.deepEqual(taskDestination({ name: 'import', book_id: 12, status: 'cancelled' }), {
    path: '/library', query: { bookId: 12 },
  })
  assert.deepEqual(taskDestination({ name: 'import', book_id: 12, status: 'done' }), {
    path: '/reader/12', query: {},
  })
})
