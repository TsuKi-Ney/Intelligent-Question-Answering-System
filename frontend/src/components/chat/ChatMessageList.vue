<template>
<div class="chat-messages">
        <div v-for="msg in displayMessages" :key="msg.id" class="message-item" :class="msg.role">
          <div v-if="msg.role === 'assistant' && !msg.is_welcome" class="assistant-identity">
            <img src="@/images/ai大模型.png" alt="" class="assistant-avatar">
            <span>Askora</span>
            <span v-if="msg.is_thinking" class="assistant-processing">
              <span class="processing-pulse" aria-hidden="true"></span>正在思考中
            </span>
          </div>
          <div
            v-if="msg.role === 'user' && msg.attachments && msg.attachments.length"
            class="message-files"
          >
            <button
              v-for="(file, index) in msg.attachments"
              :key="`${msg.id}_file_${index}`"
              class="message-file-tag"
              :class="{ clickable: canOpenSourceFile(file) }"
              :title="canOpenSourceFile(file) ? '点击查看源文件' : '源文件暂不可查看'"
              type="button"
              @click="$emit('open-file', file)"
            >
              <div class="message-file-icon">
                <span class="message-file-icon-text">F</span>
              </div>
              <div class="message-file-info">
                <span class="message-file-name">{{ file.name }}</span>
                <span class="message-file-separator">·</span>
                <span class="message-file-type">{{ file.type_label || getFileType(file.name) }}</span>
              </div>
            </button>
          </div>
          <div class="message-content-wrapper" :class="{ thinking: msg.is_thinking }">
            <div v-if="msg.is_thinking" class="thinking-status" role="status" aria-live="polite">
              <span class="thinking-phrase">{{ waitingPhrase(msg) }}</span>
              <div class="thinking-dots">
                <span class="dot"></span>
                <span class="dot"></span>
                <span class="dot"></span>
              </div>
              <span class="thinking-progress" aria-hidden="true"><span></span></span>
            </div>
            <details v-if="msg.role === 'assistant' && !msg.is_welcome && (!msg.is_thinking || (msg.is_deep_thinking && msg.reasoning_content))" class="reasoning-panel">
              <summary>
                <span v-if="msg.is_deep_thinking">{{ msg.is_thinking ? '查看实时思考' : `用时 ${formatThinkingTime(msg.thinking_seconds)}` }}</span>
                <span v-else-if="msg.is_streaming">正在回复…</span>
                <span v-else>{{ msg.response_seconds == null ? '用时未记录' : `用时 ${formatThinkingTime(msg.response_seconds)}` }}</span>
                <span class="reasoning-chevron" aria-hidden="true">›</span>
              </summary>
              <div class="reasoning-body" v-text="reasoningText(msg)"></div>
            </details>
            <div class="message-content" :class="{ 'is-streaming': msg.is_streaming }" v-if="!msg.is_thinking" v-html="formatMessage(msg.content)" @click="$emit('content-click', $event)"></div>
            <div v-if="msg.role === 'assistant' && !msg.is_welcome && !msg.is_loading && !msg.is_thinking && !msg.is_streaming" class="message-actions">
              <button v-if="failedRequest && msg.id === failedRequest.errorMessageId" class="action-btn retry-btn" type="button" @click="$emit('retry')" :disabled="isLoading">重试</button>
              <button
                @click="$emit('regenerate', msg.id)"
                class="action-btn icon-only"
                type="button"
                aria-label="重新生成"
                title="重新生成"
              >
                <svg class="action-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 3v6h6"/></svg>
                <span class="action-hover-label">重新生成</span>
              </button>
              <button
                @click="$emit('copy', msg.content, msg.id)"
                class="action-btn icon-only"
                type="button"
                :aria-label="copiedMessageId === msg.id ? '已复制' : '复制'"
                :title="copiedMessageId === msg.id ? '已复制' : '复制'"
              >
                <svg class="action-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg>
                <span v-if="copiedMessageId === msg.id" class="copy-confirmation" role="status">已复制</span>
                <span v-else class="action-hover-label">复制</span>
              </button>
            </div>
          </div>
          <div v-if="msg.role === 'user' && !msg.is_loading" class="message-actions user-message-actions" :class="{ 'is-copying': copiedMessageId === msg.id }">
              <span class="message-time">{{ msg.timestamp }}</span>
              <button class="action-btn icon-only" type="button" title="复制消息" aria-label="复制消息" @click="$emit('copy', msg.content, msg.id)">
                <svg class="action-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg>
                <span v-if="copiedMessageId === msg.id" class="copy-confirmation" role="status">已复制</span>
                <span v-else class="action-hover-label">复制</span>
              </button>
              <button class="action-btn icon-only" type="button" title="重新编辑" aria-label="重新编辑" @click="$emit('edit', msg)">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L9 17l-4 1 1-4L16.5 3.5z"/></svg>
                <span class="action-hover-label">重新编辑</span>
              </button>
          </div>
        </div>
        <div class="no-result" v-if="displayMessages.length === 0 && searchQuery.trim()">
          未找到包含“{{ searchQuery }}”的聊天记录
        </div>
      </div>
</template>

<script>
const WAITING_PHRASES = [
  '正在挠头，让我想想',
  '脑子转起来了，稍等一下',
  '翻箱倒柜找资料中…',
  '灵感正在路上，马上到',
  '正在把想法排队，一个一个来'
]

export default {
  name: "ChatMessageList",
  methods: {
    formatThinkingTime(value) {
      const elapsed = Math.max(0, Number(value) || 0)
      if (elapsed < 1) return '不足 1 秒'
      const seconds = Math.floor(elapsed)
      if (seconds < 60) return `${seconds} 秒`
      return `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒`
    },
    waitingPhrase(msg) {
      const index = Math.max(0, Number(msg.waiting_phrase_index) || 0)
      return WAITING_PHRASES[index % WAITING_PHRASES.length]
    },
    reasoningText(msg) {
      if (msg.reasoning_content) return msg.reasoning_content
      if (msg.is_deep_thinking && msg.is_thinking) return '正在等待模型返回思考内容…'
      if (msg.is_deep_thinking) return '模型没有返回可展示的思考过程。'
      if (msg.response_seconds == null) return '这条历史回答没有记录耗时或思考过程。'
      return '这条回答未开启深度思考，没有可展开的模型思考过程。'
    }
  },
  props: {
    displayMessages: { type: Array, default: () => [] },
    searchQuery: { type: String, default: "" },
    copiedMessageId: { type: String, default: null },
    failedRequest: { type: Object, default: null },
    isLoading: Boolean,
    formatMessage: { type: Function, required: true },
    canOpenSourceFile: { type: Function, required: true },
    getFileType: { type: Function, required: true }
  },
  emits: ["open-file", "content-click", "retry", "regenerate", "copy", "edit"]
}
</script>
