import { API_BASE_URL, ensureCsrfToken } from './http'

export async function streamChatMessage(formData, { signal, onEvent }) {
  const csrfToken = await ensureCsrfToken()
  const response = await fetch(`${API_BASE_URL}/send-message-stream/`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'X-CSRFToken': csrfToken },
    body: formData,
    signal,
  })

  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error || `发送失败 (${response.status})`)
  }
  if (!response.body) throw new Error('浏览器不支持读取流式响应。')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let completed = false

  const handleFrame = (frame) => {
    const lines = frame.split(/\r?\n/)
    const event = lines.find(line => line.startsWith('event:'))?.slice(6).trim() || 'message'
    const data = lines.filter(line => line.startsWith('data:')).map(line => line.slice(5).trim()).join('\n')
    if (!data) return
    const payload = JSON.parse(data)
    onEvent(event, payload)
    if (event === 'done') completed = true
    if (event === 'error') throw new Error(payload.error || '回答生成失败。')
  }

  try {
    let reading = true
    while (reading) {
      const { value, done } = await reader.read()
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true })
      const frames = buffer.split(/\r?\n\r?\n/)
      buffer = frames.pop() || ''
      frames.forEach(handleFrame)
      if (done) reading = false
    }
    if (buffer.trim()) handleFrame(buffer)
    if (!completed) throw new Error('连接中断，回答没有完整结束。')
  } finally {
    if (!completed) await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
