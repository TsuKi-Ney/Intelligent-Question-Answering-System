<template>
<aside v-if="previewFile" class="file-preview-panel" aria-label="文件预览">
      <div class="file-preview-header">
        <div class="file-preview-name" :title="previewFile.name">
          <span class="file-preview-type">{{ getFileType(previewFile.name) }}</span>
          <span class="file-preview-filename">{{ previewFile.name }}</span>
        </div>
        <div class="file-preview-actions">
          <button type="button" title="打开原文件" @click="$emit('open-original')">↗</button>
          <button type="button" title="下载文件" @click="$emit('download')">↓</button>
          <button type="button" title="关闭预览" aria-label="关闭预览" @click="$emit('close')">×</button>
        </div>
      </div>
      <div class="file-preview-body">
        <iframe v-if="previewFile.kind === 'pdf' && previewFile.embedUrl" :src="previewFile.embedUrl" :title="previewFile.name"></iframe>
        <div v-else-if="previewFile.loading" class="file-preview-state">正在读取文件…</div>
        <div v-else-if="previewFile.error" class="file-preview-state">{{ previewFile.error }}</div>
        <div v-else-if="previewFile.text !== null" class="file-preview-page">
          <pre>{{ previewFile.text }}</pre>
          <p v-if="previewFile.truncated" class="file-preview-note">预览仅显示前 10 万字，可打开原文件查看完整内容。</p>
        </div>
        <div v-else class="file-preview-state">此格式暂不支持内嵌预览，请打开或下载原文件查看。</div>
      </div>
    </aside>
</template>

<script>
export default {
  name: "ChatFilePreview",
  props: {
    previewFile: { type: Object, default: null },
    getFileType: { type: Function, required: true }
  },
  emits: ["open-original", "download", "close"]
}
</script>
