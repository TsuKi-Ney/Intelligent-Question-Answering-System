const assert = require('node:assert/strict')
const { readFile } = require('node:fs/promises')
const { test } = require('node:test')
const path = require('node:path')

async function loadTypewriter() {
  const source = await readFile(path.join(__dirname, '../src/utils/typewriter.js'), 'utf8')
  return import(`data:text/javascript,${encodeURIComponent(source)}`)
}

test('a buffered answer is revealed across multiple timer ticks', async () => {
  const { createTypewriter } = await loadTypewriter()
  const writes = []
  const writer = createTypewriter(text => writes.push(text), 1)
  writer.enqueue('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
  await writer.drain()

  assert.equal(writes.join(''), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ')
  assert.ok(writes.length > 1)
})

test('stopping discards text that has not been displayed', async () => {
  const { createTypewriter } = await loadTypewriter()
  const writes = []
  const writer = createTypewriter(text => writes.push(text), 20)
  writer.enqueue('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
  writer.cancel()
  await writer.drain()

  assert.deepEqual(writes, [])
})
