// Keep the visible response paced even when the network delivers several deltas at once.
export function createTypewriter(write, delay = 20) {
  let pending = ''
  let timer = null
  let stopped = false
  let waiters = []

  const resolveWaiters = () => {
    if (pending || timer !== null) return
    waiters.forEach(resolve => resolve())
    waiters = []
  }

  const tick = () => {
    timer = null
    if (stopped) return resolveWaiters()

    const count = Math.max(3, Math.min(16, Math.ceil(pending.length / 80)))
    const next = Array.from(pending).slice(0, count).join('')
    pending = pending.slice(next.length)
    if (next) write(next)

    if (pending) timer = setTimeout(tick, delay)
    else resolveWaiters()
  }

  return {
    enqueue(text) {
      if (stopped || !text) return
      pending += text
      if (timer === null) timer = setTimeout(tick, delay)
    },
    drain() {
      if (!pending && timer === null) return Promise.resolve()
      return new Promise(resolve => waiters.push(resolve))
    },
    cancel() {
      stopped = true
      pending = ''
      if (timer !== null) clearTimeout(timer)
      timer = null
      resolveWaiters()
    }
  }
}
