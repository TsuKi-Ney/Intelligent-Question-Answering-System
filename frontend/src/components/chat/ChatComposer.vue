<template>
<div class="prompt-area" :class="{ 'has-hint': !hasUserMessages }">
        <!-- 鍦ㄨ緭鍏ユ涓婃柟鐨勬彁绀烘枃瀛楋紝鍙湪娌℃湁鐢ㄦ埛娑堟伅鏃舵樉绀?-->
        <div v-if="!hasUserMessages" class="prompt-hint">{{ randomPromptText }}</div>
        <div class="input-container">
          <div class="input-wrapper">
            <div v-if="editingMessageId" class="editing-banner">重新编辑后，将从这条消息重新生成后续对话；原附件不会再次发送。<button type="button" @click="$emit('cancel-edit')">取消</button></div>
            <!-- 涓婁紶鏂囦欢鏄剧ず鍖哄煙 - 闆嗘垚鍒拌緭鍏ユ鍐呴儴 -->
            <div v-if="currentUploadedFiles.length > 0" class="inline-files-container">
              <div 
                v-for="(file, index) in currentUploadedFiles" 
                :key="index"
                class="file-tag"
                :class="{ clickable: canOpenSourceFile(file) }"
                :title="canOpenSourceFile(file) ? '点击查看源文件' : '源文件暂不可查看'"
                @click="$emit('open-file', file)"
              >
                <div class="file-tag-icon">
                  <img v-if="isImageFile(file)" :src="file.preview" alt="图片预览" class="file-tag-image">
                  <div v-else class="file-tag-default">
                    <img src="@/images/文件.png" alt="文件" class="file-tag-default-icon">
                  </div>
                </div>
                <div class="file-tag-info">
                  <span class="file-tag-name">{{ file.name }}</span>
                  <span class="file-tag-type">{{ getFileType(file.name) }}</span>
                </div>
                <button @click.stop="$emit('remove-file', index)" class="file-tag-remove">
                  <span class="remove-icon">×</span>
                </button>
              </div>
            </div>
            
            <div class="input-group">
              <textarea
                ref="questionInput"
                rows="1"
                placeholder="请输入问题..."
                :value="question"
                @input="onInput"
                @keydown="handleComposerKeydown"
                :disabled="isLoading"
                class="message-input"
              ></textarea>
              <div class="composer-toolbar">
                <button class="add-btn" @click="triggerFileUpload" :disabled="isLoading || Boolean(editingMessageId)" title="添加本条消息附件，不进入全局知识库">
                  +
                </button>
                <button
                  class="thinking-toggle"
                  :class="{ active: thinkingEnabled }"
                  type="button"
                  :aria-pressed="thinkingEnabled"
                  :aria-label="thinkingEnabled ? '关闭深度思考' : '开启深度思考，回答可能更慢并消耗更多额度'"
                  :disabled="isLoading"
                  @click="$emit('update:thinkingEnabled', !thinkingEnabled)"
                >
                  <svg class="thinking-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <path d="M12 2.5 13.8 9l6.2 1.8-6.2 1.8L12 19l-1.8-6.4L4 10.8 10.2 9 12 2.5Z"/>
                    <path d="m19 17 .7 1.5L21.2 19l-1.5.5L19 21l-.7-1.5-1.5-.5 1.5-.5L19 17Z"/>
                  </svg>
                  <span>深度思考</span>
                </button>
                <button v-if="isStreaming" class="send-btn stop-btn" type="button" @click="$emit('stop')" title="停止生成" aria-label="停止生成">
                  <span class="stop-icon"></span>
                </button>
                <button v-else class="send-btn" @click="$emit('send')" :disabled="isLoading" title="发送消息">
                  <svg class="send-icon" viewBox="0 0 24 24" width="18" height="18" fill="currentColor">
                    <path d="M2,21L23,12L2,3V10L17,12L2,14V21Z"/>
                  </svg>
                </button>
              </div>
            </div>
          </div>
          <p v-if="sendError" class="composer-error" role="alert">{{ sendError }}</p>
        </div>
        <input 
          type="file" 
          ref="fileInput" 
          style="display: none" 
          @change="$emit('file-upload', $event)"
          multiple
          accept=".txt,.md,.pdf,.docx"
        >
      </div>
</template>

<script>
export default {
  name: "ChatComposer",
  props: {
    question: { type: String, default: "" },
    hasUserMessages: Boolean,
    randomPromptText: { type: String, default: "" },
    editingMessageId: { type: String, default: null },
    currentUploadedFiles: { type: Array, default: () => [] },
    sendError: { type: String, default: "" },
    isLoading: Boolean,
    isStreaming: Boolean,
    thinkingEnabled: Boolean,
    canOpenSourceFile: { type: Function, required: true },
    isImageFile: { type: Function, required: true },
    getFileType: { type: Function, required: true }
  },
  emits: ["update:question", "update:thinkingEnabled", "send", "stop", "cancel-edit", "open-file", "remove-file", "file-upload"],
  methods: {
    onInput(event) {
      this.$emit("update:question", event.target.value)
      this.resizeQuestionInput()
    },
    resizeQuestionInput() {
      const input = this.$refs.questionInput
      if (!input) return
      input.style.height = "auto"
      input.style.height = Math.min(input.scrollHeight, 240) + "px"
    },
    focusInput() {
      this.resizeQuestionInput()
      this.$refs.questionInput?.focus()
    },
    triggerFileUpload() {
      this.$refs.fileInput?.click()
    },
    handleComposerKeydown(event) {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault()
        this.$emit("send")
      }
    }
  }
}
</script>
