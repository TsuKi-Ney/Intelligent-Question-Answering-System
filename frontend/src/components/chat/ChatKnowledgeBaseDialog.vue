<template>
<div class="modal-mask" v-if="visible" @click="$emit('close')"></div>
    <div class="knowledge-base-modal" v-if="visible">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>知识库管理</h3>
          <button @click="$emit('close')" class="close-btn">×</button>
        </div>
        <div class="modal-body">
          <!-- 涓婁紶鍖哄煙 -->
          <div class="upload-area">
            <input 
              type="file" 
              ref="knowledgeFileInput" 
              style="display: none" 
              @change="$emit('upload', $event)"
              multiple
              accept=".txt,.md,.pdf,.docx"
            >
            <button @click="$refs.knowledgeFileInput.click()" class="upload-btn">
              <img src="@/images/文件.png" alt="上传文件" class="upload-icon"> 上传文件到知识库
            </button>
            <p class="upload-hint">支持格式：TXT、MD、PDF、DOCX，最大 20MB</p>
          </div>
          
          <!-- 鏂囦欢鍒楄〃 -->
          <div class="file-list">
            <div class="list-header">
              <span>已有文件（{{ knowledgeBase.length }}）</span>
            </div>
            <div v-if="knowledgeBase.length === 0" class="empty-state">
              暂无文件，请先上传文档到知识库
            </div>
            <div
              v-for="file in knowledgeBase"
              :key="file.id"
              class="file-item"
              :class="{ clickable: canOpenSourceFile(file) }"
              :title="canOpenSourceFile(file) ? '点击查看源文件' : '源文件暂不可查看'"
              @click="$emit('open-file', file)"
            >
              <div class="file-info">
                <span class="file-name">{{ file.name }}</span>
                <span class="file-meta">
                  {{ formatFileSize(file.size) }} | {{ file.content_length }}字符
                </span>
                <span class="file-time">{{ formatUploadTime(file.upload_time) }}</span>
              </div>
              <button 
                @click.stop="$emit('remove-file', file.id)" 
                class="remove-btn"
                :disabled="file.is_local"
                :title="file.is_local ? '系统预设文件不可删除' : '删除文件'"
              >
                <img v-if="file.is_local" src="@/images/预设.png" alt="预设" class="file-status-icon">
                <img v-else src="@/images/删除.png" alt="删除" class="file-action-icon">
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
</template>

<script>
export default {
  name: "ChatKnowledgeBaseDialog",
  props: {
    visible: Boolean,
    knowledgeBase: { type: Array, default: () => [] },
    canOpenSourceFile: { type: Function, required: true },
    formatFileSize: { type: Function, required: true },
    formatUploadTime: { type: Function, required: true }
  },
  emits: ["close", "upload", "open-file", "remove-file"]
}
</script>
