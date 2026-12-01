import assert from 'node:assert/strict'
import test from 'node:test'

import http, { subscribeTask } from '../src/api/index.js'

test('a missing task ends tracking after the stream drops', async t => {
  let source
  const oldAdapter = http.defaults.adapter
  globalThis.EventSource = class {
    constructor() { source = this }
    addEventListener() {}
    close() { this.closed = true }
  }
  t.after(() => {
    http.defaults.adapter = oldAdapter
    delete globalThis.EventSource
  })
  let requests = 0
  http.defaults.adapter = async config => {
    requests += 1
    throw Object.assign(new Error('Not Found'), { config, response: { status: 404 } })
  }
  const result = subscribeTask('missing', () => assert.fail('unexpected progress'))
  source.onerror()
  await assert.rejects(result, /找不到该任务/)
  assert.equal(requests, 1)
  assert.equal(source.closed, true)
})
