<template>
  <div class="chat-container" :class="{ 'with-preview': Boolean(previewFile) }">
    <!-- 宸︿晶瀵艰埅鏍?-->
    <ChatSidebar
      :is-sidebar-collapsed="isSidebarCollapsed"
      :is-history-expanded="isHistoryExpanded"
      :chat-sessions="chatSessions"
      :current-chat-id="currentChatId"
      :user="user"
      @toggle-sidebar="toggleSidebar"
      @new-chat="startNewChat"
      @open-search="showSearchModal"
      @open-knowledge="toggleKnowledgeBase"
      @open-export="showExportModal"
      @toggle-history="toggleHistoryList"
      @load-chat="loadChatSession"
      @export-chat="exportChatSession"
      @delete-chat="deleteChatSession"
      @open-profile="toggleProfile"
      @logout="handleLogout"
    />

    <!-- 涓诲唴瀹瑰尯 -->
    <main class="main-content">
      <!-- 妯″瀷閫夋嫨鍖?-->

      <!-- 鑱婂ぉ娑堟伅灞曠ず鍖哄煙 -->
      <ChatMessageList
        :display-messages="displayMessages"
        :search-query="searchQuery"
        :copied-message-id="copiedMessageId"
        :failed-request="failedRequest"
        :is-loading="isLoading"
        :format-message="formatMessage"
        :can-open-source-file="canOpenSourceFile"
        :get-file-type="getFileType"
        @open-file="openSourceFile"
        @content-click="handleMessageContentClick"
        @retry="retryFailedMessage"
        @regenerate="regenerateMessage"
        @copy="copyMessage"
        @edit="editUserMessage"
      />
      <ChatComposer
        ref="chatComposer"
        v-model:question="question"
        v-model:thinking-enabled="thinkingEnabled"
        :has-user-messages="hasUserMessages"
        :random-prompt-text="randomPromptText"
        :editing-message-id="editingMessageId"
        :current-uploaded-files="currentUploadedFiles"
        :send-error="sendError"
        :is-loading="isLoading"
        :is-streaming="Boolean(streamController)"
        :can-open-source-file="canOpenSourceFile"
        :is-image-file="isImageFile"
        :get-file-type="getFileType"
        @send="sendMessage"
        @stop="stopGenerating"
        @cancel-edit="cancelMessageEdit"
        @open-file="openSourceFile"
        @remove-file="removeUploadedFile"
        @file-upload="handleFileUpload"
      />
    </main>

    <ChatFilePreview
      :preview-file="previewFile"
      :get-file-type="getFileType"
      @open-original="openPreviewOriginal"
      @download="downloadPreviewFile"
      @close="closeFilePreview"
    />

    <!-- 瀵煎嚭鏍煎紡閫夋嫨寮圭獥 -->
    <div class="modal-mask" v-if="showExportDialog" @click="hideExportModal"></div>
    <div class="export-modal" v-if="showExportDialog">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>导出聊天记录</h3>
          <button @click="hideExportModal" class="close-btn">×</button>
        </div>
        <div class="modal-body">
          <div class="export-info">
            <p><strong>对话标题：</strong> {{ exportChatTitle }}</p>
            <p><strong>消息数量:</strong> {{ exportMessageCount }} 条</p>
          </div>
          
          <div class="format-selection">
            <h4>选择导出格式：</h4>
            <div class="format-options">
              <label 
                v-for="format in availableFormats" 
                :key="format.value"
                class="format-option"
                :class="{ disabled: !format.available }"
              >
                <input 
                  type="radio" 
                  :value="format.value" 
                  v-model="selectedExportFormat"
                  :disabled="!format.available"
                >
                <span class="format-label">{{ format.label }}</span>
                <span v-if="!format.available" class="format-note">需要安装依赖</span>
              </label>
            </div>
          </div>
          
          <div class="export-actions">
            <button @click="hideExportModal" class="btn-secondary">取消</button>
            <button 
              @click="confirmExport" 
              class="btn-primary"
              :disabled="!selectedExportFormat || isExporting"
            >
              {{ isExporting ? '导出中...' : '开始导出' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- 鎼滅储鑱婂ぉ寮圭獥 -->
    <div class="modal-mask" v-if="showSearchDialog" @click="hideSearchModal"></div>
    <div class="search-modal" v-if="showSearchDialog">
      <div class="modal-content" @click.stop>
        <div class="modal-header">
          <h3>搜索聊天记录</h3>
          <button @click="hideSearchModal" class="close-btn">×</button>
        </div>
        <div class="modal-body">
          <div class="search-input-container">
            <input 
              type="text" 
              v-model="searchModalQuery" 
              placeholder="搜索聊天记录..."
              @input="searchInModal"
              class="search-modal-input"
            >
            <img src="@/images/搜索.png" alt="搜索" class="search-modal-icon">
          </div>
          
          <div v-if="searchModalQuery && searchResults.length === 0" class="no-results">
            未找到包含“{{ searchModalQuery }}”的聊天记录
          </div>
          
          <div class="search-results" v-if="searchResults.length > 0">
            <div class="results-header">
              <img src="@/images/新聊天.png" alt="新聊天" class="results-icon"> 新聊天
            </div>
            <div class="results-section">
              <div class="results-label">今天</div>
              <div 
                v-for="(result, index) in searchResults" 
                :key="result.id || index"
                class="search-result-item"
                @click="loadSearchResult(result.chat_id)"
              >
                <div class="result-icon">
                  <img src="@/images/会话.png" alt="会话" class="result-icon-img">
                </div>
                <div class="result-content">
                  <div class="result-title">{{ result.chat_title || '未命名对话' }}</div>
                  <div class="result-preview">{{ result.content.substring(0, 50) }}...</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 鐭ヨ瘑搴撶鐞嗗脊绐?-->
    <ChatKnowledgeBaseDialog
      :visible="showKnowledgeBase"
      :knowledge-base="knowledgeBase"
      :can-open-source-file="canOpenSourceFile"
      :format-file-size="formatFileSize"
      :format-upload-time="formatUploadTime"
      @close="toggleKnowledgeBase"
      @upload="handleKnowledgeFileUpload"
      @open-file="openSourceFile"
      @remove-file="removeFromKnowledgeBase"
    />

    <div class="modal-mask" v-if="showDeleteDialog" @click="hideDeleteDialog"></div>
    <div class="delete-modal" v-if="showDeleteDialog">
      <div class="modal-content" @click.stop>
        <div class="delete-modal-header">
          <h3>{{ deleteDialogTitle }}</h3>
        </div>
        <div class="delete-modal-body">
          <p>{{ deleteDialogMessage }}</p>
          <p class="delete-warning">{{ deleteDialogWarning }}</p>
        </div>
        <div class="delete-modal-actions">
          <button @click="hideDeleteDialog" class="btn-cancel">取消</button>
          <button @click="confirmDelete" class="btn-delete">{{ deleteButtonText }}</button>
        </div>
      </div>
    </div>

    <!-- 涓汉淇℃伅寮圭獥 -->
    <div class="user-profile-mask" v-if="isProfileVisible" @click="toggleProfile"></div>
    <div class="user-profile" v-if="isProfileVisible">
      <div class="profile-card" @click.stop>
        <h3>个人信息</h3>
        <div class="profile-info">
          <p><strong>用户名：</strong>{{ user.username }}</p>
          <p><strong>邮箱：</strong>{{ user.email || '未设置' }}</p>
          <p><strong>用户ID：</strong>{{ user.id }}</p>
          <p><strong>登录时间：</strong>{{ loginTime }}</p>
        </div>
        <div class="profile-actions">
          <button class="action-btn secondary" @click="toggleProfile">关闭</button>
          <button class="action-btn primary">个人设置</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import katex from 'katex';
import 'katex/dist/katex.min.css';
import hljs from 'highlight.js/lib/core';
import python from 'highlight.js/lib/languages/python';
import javascript from 'highlight.js/lib/languages/javascript';
import typescript from 'highlight.js/lib/languages/typescript';
import json from 'highlight.js/lib/languages/json';
import bash from 'highlight.js/lib/languages/bash';
import css from 'highlight.js/lib/languages/css';
import xml from 'highlight.js/lib/languages/xml';
import sql from 'highlight.js/lib/languages/sql';
import java from 'highlight.js/lib/languages/java';
import api, { exportChatFile, getSourceFileUrl } from '../services/chatApi';
import { streamChatMessage } from '../services/chatStream';
import { createTypewriter } from '../utils/typewriter';
import accountApi from '../services/api';
import ChatSidebar from '../components/chat/ChatSidebar.vue';
import ChatMessageList from '../components/chat/ChatMessageList.vue';
import ChatComposer from '../components/chat/ChatComposer.vue';
import ChatFilePreview from '../components/chat/ChatFilePreview.vue';
import ChatKnowledgeBaseDialog from '../components/chat/ChatKnowledgeBaseDialog.vue';

Object.entries({ python, javascript, typescript, json, bash, css, xml, sql, java })
  .forEach(([name, grammar]) => hljs.registerLanguage(name, grammar));

export default {
  name: 'HomeView',
  components: { ChatSidebar, ChatMessageList, ChatComposer, ChatFilePreview, ChatKnowledgeBaseDialog },
  data() {
    return {
      question: '',
      thinkingEnabled: true,
      displayMessages: [],
      chatSessions: [],
      currentChatId: null,
      currentChatTitle: '新对话',
      knowledgeBase: [],
      isLoading: false,
      streamController: null,
      activeTypewriter: null,
      failedRequest: null,
      sendError: '',
      searchQuery: '',
      searchResultCount: null,
      showKnowledgeBase: false,
      
      // 瀵煎嚭鐩稿叧
      showExportDialog: false,
      availableFormats: [
        {value: 'txt', label: '文本文件 (.txt)', available: true},
        {value: 'md', label: 'Markdown (.md)', available: true},
        {value: 'docx', label: 'Word 文档 (.docx)', available: true},
        {value: 'pdf', label: 'PDF 文档 (.pdf)', available: true}
      ],
      selectedExportFormat: 'txt',
      exportChatId: null,
      exportChatTitle: '',
      exportMessageCount: 0,
      isExporting: false,
      
      // 鎼滅储鑱婂ぉ寮圭獥
      showSearchDialog: false,
      searchModalQuery: '',
      searchResults: [],
      
      user: { username: '用户', email: '', id: '' },
      isProfileVisible: false,
      loginTime: '',
      
      // 鍒犻櫎纭瀵硅瘽妗?
      showDeleteDialog: false,
      deleteDialogTitle: '',
      deleteDialogMessage: '',
      deleteDialogWarning: '',
      deleteButtonText: '删除',
      deleteAction: null,
      deleteParams: null,
      isSidebarCollapsed: false,
      isHistoryExpanded: true,
      copiedMessageId: null,
      editingMessageId: null,
      draftBeforeEdit: '',
      
      // 褰撳墠瀵硅瘽涓殑涓婁紶鏂囦欢
      currentUploadedFiles: [],
      localFileMap: {},
      previewFile: null,
      
      // 闅忔満鎻愮ず璇殑绱㈠紩锛岀敤浜庡湪椤甸潰鍒濆鍖栨椂鐢熸垚闅忔満鎻愮ず
      promptTextIndex: Math.floor(Math.random() * 1000)
    };
  },
  computed: {
    // 鍒ゆ柇鏄惁鏈夌敤鎴锋秷鎭?
    hasUserMessages() {
      return this.displayMessages.some(msg => msg.role === 'user');
    },

    // 鍔ㄦ€侀殢鏈烘彁绀鸿
    randomPromptText() {
      const hour = new Date().getHours();
      const username = this.user.username || '\u670b\u53cb';
      const greeting =
        hour >= 6 && hour < 12
          ? '\u65e9\u4e0a\u597d'
          : hour >= 12 && hour < 18
            ? '\u4e0b\u5348\u597d'
            : hour >= 18 && hour < 22
              ? '\u665a\u4e0a\u597d'
              : '\u591c\u6df1\u4e86';
      const messages = [
        `${greeting}\uff0c${username}`,
        `${greeting}\uff0c${username}\uff0c\u4eca\u5929\u60f3\u804a\u70b9\u4ec0\u4e48\uff1f`,
        `${greeting}\uff0c${username}\uff0c\u6211\u5728\u8fd9\u91cc\u7b49\u4f60\u63d0\u95ee`,
        `${greeting}\uff0c${username}\uff0c\u6709\u4ec0\u4e48\u6211\u53ef\u4ee5\u5e2e\u4f60\u7684\uff1f`,
        '\u4eca\u5929\u60f3\u804a\u4ec0\u4e48\uff1f',
        '\u6709\u4ec0\u4e48\u95ee\u9898\uff0c\u5c3d\u7ba1\u95ee\u6211',
        '\u6211\u5df2\u7ecf\u51c6\u5907\u597d\u4e86',
        '\u6765\u5f00\u59cb\u4eca\u5929\u7684\u5bf9\u8bdd\u5427',
        '\u60f3\u5148\u95ee\u6587\u6863\u5185\u5bb9\uff0c\u8fd8\u662f\u76f4\u63a5\u804a\u5929\uff1f',
        '\u4f60\u53ef\u4ee5\u4ece\u4efb\u4f55\u95ee\u9898\u5f00\u59cb',
        '\u6211\u5728\u8fd9\u91cc\uff0c\u968f\u65f6\u53ef\u4ee5\u7ee7\u7eed'
      ];
      return messages[this.promptTextIndex % messages.length];
    },

  },
  mounted() {
    this.initData();
    this.loginTime = new Date().toLocaleString('zh-CN');
    this.loadExportFormats();
    
    // 娣诲姞鍏ㄥ眬鐨刢opyCode鍑芥暟锛堝吋瀹规棫浠ｇ爜锛?
    window.copyCode = this.copyCode;
    
    // 娣诲姞鏂扮殑鍏ㄥ眬copyCodeBlock鍑芥暟
    window.copyCodeBlock = this.copyCodeBlock;
    
    // 姣忔椤甸潰鍔犺浇鏃剁敓鎴愭柊鐨勯殢鏈虹储寮?
    this.promptTextIndex = Math.floor(Math.random() * 1000);
  },
  beforeUnmount() {
    this.stopGenerating();
    this.closeFilePreview();
    Object.values(this.localFileMap).forEach(file => {
      if (file.preview) URL.revokeObjectURL(file.preview);
    });
  },
  methods: {
    toggleSidebar() {
      this.isSidebarCollapsed = !this.isSidebarCollapsed;
    },

    toggleHistoryList() {
      this.isHistoryExpanded = !this.isHistoryExpanded;
    },

    async initData() {
      this.isLoading = true;
      try {
        const response = await accountApi.getUserInfo();
        this.user = response.data;
        localStorage.setItem('user', JSON.stringify(response.data));
        localStorage.setItem('isAuthenticated', 'true');
        await this.loadCurrentChat();
        await Promise.all([this.loadChatSessions(), this.loadKnowledgeBase()]);
      } catch (error) {
        console.error('初始化失败：', error);
        if (error.response?.status === 401) {
          localStorage.removeItem('isAuthenticated');
          localStorage.removeItem('user');
          this.$router.replace('/login');
        }
      } finally {
        this.isLoading = false;
      }
    },

    showSearchModal() {
      this.showSearchDialog = true;
      this.searchModalQuery = '';
      this.searchResults = [];
    },

    hideSearchModal() {
      this.showSearchDialog = false;
      this.searchModalQuery = '';
      this.searchResults = [];
    },

    async searchInModal() {
      const query = this.searchModalQuery.trim();
      if (!query) {
        this.searchResults = [];
        return;
      }

      try {
        const res = await api.post('/search-messages/', { query });
        this.searchResults = res.messages || [];
      } catch (error) {
        console.error('搜索失败:', error);
        this.searchResults = [];
      }
    },

    loadSearchResult(chatId) {
      this.hideSearchModal();
      if (chatId && chatId !== this.currentChatId) {
        this.loadChatSession(chatId);
      }
    },

    // 瀵煎嚭鏍煎紡鐩稿叧
    async loadExportFormats() {
      try {
        const res = await api.get('/get-export-formats/');
        if (res.success) {
          this.availableFormats = res.formats;
          const defaultFormat = this.availableFormats.find(f => f.available);
          if (defaultFormat) {
            this.selectedExportFormat = defaultFormat.value;
          }
        }
      } catch (error) {
        console.error('加载导出格式失败:', error);
      }
    },

    showExportModal() {
      this.exportChatId = this.currentChatId;
      this.exportChatTitle = this.currentChatTitle || '当前对话';
      this.exportMessageCount = this.displayMessages.filter(msg => !msg.is_welcome && !msg.is_loading).length;
      this.showExportDialog = true;
    },

    hideExportModal() {
      this.showExportDialog = false;
      this.exportChatId = null;
      this.isExporting = false;
    },

    async exportChatSession(chatId) {
      const session = this.chatSessions.find(s => s.id === chatId);
      if (session) {
        this.exportChatId = chatId;
        this.exportChatTitle = session.title;
        this.exportMessageCount = session.message_count;
        this.showExportDialog = true;
      }
    },

    async confirmExport() {
      if (!this.selectedExportFormat) {
        alert('请选择导出格式');
        return;
      }

      this.isExporting = true;
      try {
        const response = await exportChatFile({
          chat_id: this.exportChatId,
          format: this.selectedExportFormat
        });
        
        const contentDisposition = response.headers['content-disposition'];
        let filename = `聊天记录_${new Date().toISOString().slice(0, 10)}.${this.selectedExportFormat}`;
        if (contentDisposition) {
          const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
          if (match) {
            filename = match[1].replace(/['"]/g, '');
          }
        }
        
        const blob = new Blob([response.data]);
        const url = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(url);
        
        this.hideExportModal();
      } catch (error) {
        console.error('导出失败:', error);
        alert('导出失败，请重试');
      } finally {
        this.isExporting = false;
      }
    },

    // 鑱婂ぉ浼氳瘽绠＄悊
    async startNewChat() {
      if (this.streamController) return;
      try {
        this.failedRequest = null;
        this.editingMessageId = null;
        const res = await api.post('/new-chat/');
        this.sendError = '';
        this.currentChatId = res.chat_id;
        this.currentChatTitle = res.title;
        this.displayMessages = res.messages || [];
        this.clearSearch();
        // 鐢熸垚鏂扮殑闅忔満鎻愮ず璇储寮?
        this.promptTextIndex = Math.floor(Math.random() * 1000);
        await this.loadChatSessions();
      } catch (error) {
        console.error('创建新对话失败：', error);
        if (error.response?.data?.code === 'busy') this.sendError = error.response.data.error;
      }
    },

    async loadChatSessions() {
      try {
        const res = await api.get('/get-chat-sessions/');
        this.chatSessions = res.sessions || [];
      } catch (error) {
        console.error('加载聊天会话失败:', error);
      }
    },

    async loadCurrentChat() {
      const currentChat = await api.get('/current-chat/');
      this.currentChatId = currentChat.chat_id;
      this.currentChatTitle = currentChat.title;
      this.displayMessages = currentChat.messages || [];
      this.sendError = currentChat.is_processing ? '另一页面正在生成回答，请等待完成后刷新。' : '';
    },

    async loadChatSession(chatId) {
      if (this.streamController) return;
      if (chatId === this.currentChatId) return;
      
      this.isLoading = true;
      try {
        this.editingMessageId = null;
        const res = await api.post('/load-chat-session/', { chat_id: chatId });
        if (res.success) {
          this.failedRequest = null;
          this.currentChatId = res.chat_id;
          this.currentChatTitle = res.title;
          this.displayMessages = res.messages || [];
          this.clearSearch();
        }
      } catch (error) {
        console.error('加载聊天会话失败:', error);
        if (error.response?.data?.code === 'busy') this.sendError = error.response.data.error;
      } finally {
        this.isLoading = false;
      }
    },

    async deleteChatSession(chatId) {
      const session = this.chatSessions.find(s => s.id === chatId);
      const title = session ? session.title : '未命名对话';
      
      this.showDeleteConfirmation(
        '删除聊天',
        `这会删除“${title}”。`,
        '删除后，这个对话中的消息记录将无法恢复。',
        'performDeleteChatSession',
        chatId,
        '删除'
      );
    },

    async performDeleteChatSession(chatId) {
      try {
        const res = await api.post('/delete-chat-session/', { chat_id: chatId });
        if (res.success) {
          if (chatId === this.currentChatId) await this.loadCurrentChat();
          await this.loadChatSessions();
        }
      } catch (error) {
        console.error('删除聊天会话失败:', error);
        if (error.response?.data?.code === 'busy') this.sendError = error.response.data.error;
      }
    },

    async refreshChatSessions() {
      await this.loadChatSessions();
    },

    // 娑堟伅鍙戦€佸拰鎼滅储
    async sendMessage(options = {}) {
      const question = this.question.trim();
      if (!question || this.isLoading) return;

      const retry = options?.retry === true;
      const selectedThinking = options?.thinking ?? this.thinkingEnabled;
      const editMessageId = this.editingMessageId;
      let streamStarted = false;
      const pendingFiles = [...this.currentUploadedFiles];
      const attachments = this.createMessageAttachments();
      const timestamp = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
      const optimisticUserId = 'user_' + Date.now();
      const streamId = 'stream_' + Date.now();
      const streamMessage = {
        id: streamId,
        role: 'assistant',
        content: '',
        timestamp,
        is_thinking: true,
        is_deep_thinking: selectedThinking,
        reasoning_content: '',
        thinking_seconds: 0,
        response_seconds: 0,
        waiting_phrase_index: 0,
        is_streaming: true
      };
      const thinkingStartedAt = Date.now();
      let reasoningFinished = false;
      const thinkingTimer = window.setInterval(() => {
        const elapsedMs = Date.now() - thinkingStartedAt;
        const elapsed = Math.floor(elapsedMs / 1000);
        streamMessage.response_seconds = elapsed;
        streamMessage.waiting_phrase_index = Math.floor(elapsedMs / 3500);
        if (selectedThinking && !reasoningFinished) streamMessage.thinking_seconds = elapsed;
      }, 1000);

      this.isLoading = true;
      this.failedRequest = null;
      this.sendError = '';
      this.displayMessages.push({
        id: optimisticUserId,
        role: 'user',
        content: question,
        timestamp,
        attachments
      }, streamMessage);
      this.question = '';
      this.clearUploadedFiles(true);
      this.$nextTick(this.resizeQuestionInput);
      this.$nextTick(this.scrollToLatestMessage);

      const controller = new AbortController();
      this.streamController = controller;
      const typewriter = createTypewriter(fragment => {
        const current = this.displayMessages.find(message => message.id === streamId);
        if (!current) return;
        current.is_thinking = false;
        current.content += fragment;
        this.$nextTick(this.scrollToLatestMessage);
      });
      this.activeTypewriter = typewriter;
      let finalPayload = null;
      let errorPayload = null;
      const formData = new FormData();
      formData.append('question', question);
      formData.append('thinking', String(selectedThinking));
      formData.append('attachment_ids', JSON.stringify(pendingFiles.map(item => item.local_id)));
      pendingFiles.forEach(item => formData.append('files', item.file));
      if (retry) formData.append('retry', 'true');
      if (editMessageId) formData.append('edit_message_id', editMessageId);

      try {
        await streamChatMessage(formData, {
          signal: controller.signal,
          onEvent: (event, payload) => {
            if (event === 'start') {
              streamStarted = true;
              this.sendError = '';
              this.editingMessageId = null;
              this.draftBeforeEdit = '';
              this.currentChatId = payload.chat_id;
              this.currentChatTitle = payload.chat_title;
              this.displayMessages = [...(payload.messages || []), streamMessage];
            } else if (event === 'delta') {
              typewriter.enqueue(payload.delta || '');
            } else if (event === 'reasoning_delta') {
              streamMessage.reasoning_content += payload.delta || '';
            } else if (event === 'reasoning_done') {
              reasoningFinished = true;
              streamMessage.thinking_seconds = payload.seconds;
            } else if (event === 'done' || event === 'error') {
              if (event === 'done') finalPayload = payload;
              else errorPayload = payload;
              if (payload.chat_id) this.currentChatId = payload.chat_id;
              if (payload.chat_title) this.currentChatTitle = payload.chat_title;
            }
            this.$nextTick(this.scrollToLatestMessage);
          }
        });
        await typewriter.drain();
        if (controller.signal.aborted) throw new DOMException('生成已停止', 'AbortError');
        if (finalPayload?.messages) this.displayMessages = finalPayload.messages;
        this.clearSearch();
        await this.loadChatSessions();
      } catch (error) {
        if (!streamStarted) {
          this.displayMessages = this.displayMessages.filter(message =>
            message.id !== optimisticUserId && message.id !== streamId
          );
          this.question = question;
          this.currentUploadedFiles = pendingFiles;
          this.sendError = errorPayload?.error || error.message || '发送失败，请重试。';
          this.$nextTick(this.resizeQuestionInput);
          return;
        }
        if (controller.signal.aborted) typewriter.cancel();
        else await typewriter.drain();
        if (errorPayload?.messages) this.displayMessages = errorPayload.messages;
        const current = this.displayMessages.find(message => message.id === streamId);
        if (current) {
          current.is_thinking = false;
          current.is_streaming = false;
          current.is_error = true;
          current.content = controller.signal.aborted
            ? (current.content.trim() || '生成已停止。')
            : (current.content.trim() || error.message || '发送失败，请重试。');
        }
        const lastAnswer = [...this.displayMessages].reverse().find(message => message.role === 'assistant');
        this.failedRequest = {
          question,
          thinking: selectedThinking,
          files: pendingFiles,
          editMessageId: streamStarted ? null : editMessageId,
          errorMessageId: lastAnswer?.id || streamId
        };
        await this.loadChatSessions();
      } finally {
        if (thinkingTimer !== null) window.clearInterval(thinkingTimer);
        typewriter.cancel();
        this.activeTypewriter = null;
        this.streamController = null;
        this.isLoading = false;
        this.$nextTick(this.scrollToLatestMessage);
      }
    },

    stopGenerating() {
      this.activeTypewriter?.cancel();
      this.streamController?.abort();
    },

    async retryFailedMessage() {
      if (!this.failedRequest || this.isLoading) return;
      const { question, files, editMessageId, thinking } = this.failedRequest;
      this.question = question;
      this.currentUploadedFiles = files;
      this.editingMessageId = editMessageId;
      await this.sendMessage({ retry: true, thinking });
    },

    scrollToLatestMessage() {
      const messages = this.$el?.querySelector('.chat-messages');
      if (messages) messages.scrollTop = messages.scrollHeight;
    },

    async searchChat() {
      const query = this.searchQuery.trim();
      if (!query) {
        this.clearSearch();
        return;
      }

      this.isLoading = true;
      try {
        const res = await api.post('/search-messages/', { query });
        this.displayMessages = res.messages || [];
        this.searchResultCount = res.count || 0;
      } catch (error) {
        console.error('搜索聊天记录失败:', error);
        alert('搜索失败，请重试');
      } finally {
        this.isLoading = false;
      }
    },

    clearSearch() {
      this.searchQuery = '';
      this.searchResultCount = null;
      if (this.currentChatId) {
        this.loadChatSession(this.currentChatId);
      }
    },

    // 鐭ヨ瘑搴撶鐞?
    toggleKnowledgeBase() {
      this.showKnowledgeBase = !this.showKnowledgeBase;
      if (this.showKnowledgeBase) {
        this.loadKnowledgeBase();
      }
    },

    async loadKnowledgeBase() {
      try {
        const res = await api.get('/get-knowledge-base/');
        this.knowledgeBase = res.files || [];
      } catch (error) {
        console.error('加载知识库失败：', error);
      }
    },

    async handleKnowledgeFileUpload(event) {
      const files = event.target.files;
      if (!files.length || this.isLoading) return;

      this.isLoading = true;
      
      for (let i = 0; i < files.length; i++) {
        const formData = new FormData();
        formData.append('file', files[i]);

        try {
          const res = await api.post('/upload-to-knowledge-base/', formData, {
            headers: { 'Content-Type': 'multipart/form-data' }
          });
          
          if (res.success) {
            this.knowledgeBase = res.knowledge_base || [];
          } else {
            console.error('上传失败:', res.error || '上传失败');
          }
        } catch (error) {
          console.error('文件上传失败:', error);
          alert(`上传文件 ${files[i].name} 失败`);
        }
      }

      this.isLoading = false;
      event.target.value = '';
    },

    async removeFromKnowledgeBase(fileId) {
      const file = this.knowledgeBase.find(f => f.id === fileId);
      const fileName = file ? file.name : '未知文件';
      
      this.showDeleteConfirmation(
        '删除文件',
        `确定要从知识库中删除“${fileName}”吗？`,
        '此操作不可撤销，文件将从知识库中永久删除。',
        'performRemoveFromKnowledgeBase',
        fileId,
        '删除'
      );
    },

    async performRemoveFromKnowledgeBase(fileId) {
      try {
        const res = await api.post('/remove-from-knowledge-base/', { file_id: fileId });
        if (res.success) {
          this.knowledgeBase = res.knowledge_base || [];
        }
      } catch (error) {
        console.error('删除文件失败:', error);
      }
    },

    async refreshKnowledgeBase() {
      await this.loadKnowledgeBase();
    },

    // 鏂囦欢涓婁紶澶勭悊
    async handleFileUpload(event) {
      const files = event.target.files;
      if (!files.length || this.isLoading) return;

      for (let i = 0; i < files.length; i++) {
        const file = files[i];
        if (this.currentUploadedFiles.length >= 5) {
          alert('每条消息最多添加 5 个文件。');
          break;
        }
        if (!this.isDocumentFile(file)) {
          alert('聊天附件仅支持 TXT、MD、PDF、DOCX。');
          continue;
        }
        if (file.size > 20 * 1024 * 1024) {
          alert(`文件 ${file.name} 超过 20MB。`);
          continue;
        }
        
        const fileObj = {
          name: file.name,
          size: file.size,
          type: file.type,
          file: file,
          local_id: `local_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`,
          preview: URL.createObjectURL(file)
        };
        this.localFileMap[fileObj.local_id] = fileObj;
        
        this.currentUploadedFiles.push(fileObj);
        
      }
      
      event.target.value = '';
    },

    isImageFile(file) {
      const imageTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'];
      return imageTypes.includes(file.type);
    },

    isDocumentFile(file) {
      const documentTypes = [
        'text/plain',
        'text/markdown', 
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
      ];
      const documentExtensions = ['.txt', '.md', '.pdf', '.docx'];
      return documentTypes.includes(file.type) || 
             documentExtensions.some(ext => file.name.toLowerCase().endsWith(ext));
    },

    getFileType(fileName) {
      const ext = fileName.split('.').pop().toLowerCase();
      const typeMap = {
        'txt': '文本',
        'md': 'Markdown',
        'pdf': 'PDF',
        'docx': 'Word',
        'doc': 'Word',
        'png': '图片',
        'jpg': '图片',
        'jpeg': '图片',
        'gif': '图片',
        'webp': '图片'
      };
      return typeMap[ext] || '文件';
    },

    canOpenSourceFile(file) {
      return Boolean(file?.file_id || file?.id || file?.preview || this.localFileMap[file?.local_id]);
    },

    normalizeSourceFilePayload(file) {
      if (!file) return {};
      return {
        file_id: file.file_id || file.id || '',
        name: file.name || ''
      };
    },

    async openSourceFile(file) {
      if (!this.canOpenSourceFile(file)) return;
      this.closeFilePreview();
      const localFile = file.file ? file : this.localFileMap[file.local_id];
      const fileId = file.file_id || file.id;
      const url = localFile?.preview || getSourceFileUrl(this.normalizeSourceFilePayload(file));
      if (!url) return;
      const name = file.name || localFile?.name || '文件';
      const extension = name.split('.').pop().toLowerCase();
      const preview = { name, url, kind: extension === 'pdf' ? 'pdf' : 'text', text: null, loading: true, truncated: false, embedUrl: null, error: '' };
      this.previewFile = preview;
      this.showKnowledgeBase = false;
      try {
        if (extension === 'pdf') {
          let embedUrl = localFile?.preview;
          if (!embedUrl) {
            const response = await fetch(url, { credentials: 'include' });
            if (!response.ok) throw new Error('PDF 加载失败');
            embedUrl = URL.createObjectURL(await response.blob());
          }
          if (this.previewFile?.url === url) this.previewFile.embedUrl = embedUrl;
          else if (embedUrl !== localFile?.preview) URL.revokeObjectURL(embedUrl);
        } else if (localFile?.file && ['txt', 'md'].includes(extension)) {
          const text = await localFile.file.text();
          if (this.previewFile?.url === url) {
            this.previewFile.text = text.slice(0, 100000);
            this.previewFile.truncated = text.length > 100000;
          }
        } else if (localFile?.file) {
          const formData = new FormData();
          formData.append('file', localFile.file);
          const result = await api.post('/preview-chat-attachment/', formData);
          if (this.previewFile?.url === url) {
            this.previewFile.text = result.text;
            this.previewFile.truncated = result.truncated;
          }
        } else if (fileId) {
          const result = await api.get('/preview-file/', { params: { file_id: fileId } });
          if (this.previewFile?.url === url) {
            this.previewFile.text = result.text;
            this.previewFile.truncated = result.truncated;
          }
        }
      } catch (error) {
        console.error('文件预览失败:', error);
        if (this.previewFile?.url === url) this.previewFile.error = '预览失败，请尝试打开或下载原文件。';
      } finally {
        if (this.previewFile?.url === url) this.previewFile.loading = false;
      }
    },

    closeFilePreview() {
      if (this.previewFile?.embedUrl && this.previewFile.embedUrl !== this.previewFile.url) {
        URL.revokeObjectURL(this.previewFile.embedUrl);
      }
      this.previewFile = null;
    },

    openPreviewOriginal() {
      if (this.previewFile?.url) window.open(this.previewFile.url, '_blank', 'noopener');
    },

    async downloadPreviewFile() {
      if (!this.previewFile?.url) return;
      try {
        const response = await fetch(this.previewFile.url, { credentials: 'include' });
        if (!response.ok) throw new Error('下载失败');
        const blobUrl = URL.createObjectURL(await response.blob());
        const link = document.createElement('a');
        link.href = blobUrl;
        link.download = this.previewFile.name;
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      } catch (error) {
        console.error('下载文件失败:', error);
        alert('下载失败，请稍后重试。');
      }
    },

    createMessageAttachments() {
      return this.currentUploadedFiles.map(file => ({
        name: file.name,
        type_label: this.getFileType(file.name),
        file_id: file.file_id || '',
        local_id: file.local_id || ''
      }));
    },

    removeUploadedFile(index) {
      const file = this.currentUploadedFiles[index];
      if (file.preview) {
        URL.revokeObjectURL(file.preview);
      }
      if (file.local_id) delete this.localFileMap[file.local_id];
      this.currentUploadedFiles.splice(index, 1);
    },

    triggerFileUpload() {
      this.$refs.chatComposer?.triggerFileUpload();
    },

    clearUploadedFiles(preservePreviews = false) {
      this.currentUploadedFiles.forEach(file => {
        if (file.preview && !preservePreviews) {
          URL.revokeObjectURL(file.preview);
        }
        if (!preservePreviews && file.local_id) delete this.localFileMap[file.local_id];
      });
      this.currentUploadedFiles = [];
    },

    // 杈呭姪鏂规硶
    async regenerateMessage(messageId) {
      const index = this.displayMessages.findIndex(m => m.id === messageId);
      if (index < 0 || this.isLoading) return;
      const previousUser = [...this.displayMessages.slice(0, index)].reverse().find(m => m.role === 'user');
      const question = this.displayMessages[index].question || previousUser?.content;
      if (!question) return;
      this.question = question;
      await this.sendMessage();
    },

    resizeQuestionInput() {
      this.$refs.chatComposer?.resizeQuestionInput();
    },

    editUserMessage(message) {
      if (this.isLoading) return;
      if (!this.editingMessageId) this.draftBeforeEdit = this.question;
      this.editingMessageId = message.id;
      this.question = message.content;
      this.$nextTick(() => {
        this.resizeQuestionInput();
        this.$refs.chatComposer?.focusInput();
      });
    },

    cancelMessageEdit() {
      this.editingMessageId = null;
      this.question = this.draftBeforeEdit;
      this.draftBeforeEdit = '';
      this.$nextTick(this.resizeQuestionInput);
    },

    copyMessage(content, messageId) {
      navigator.clipboard.writeText(content)
        .then(() => {
          this.copiedMessageId = messageId;
          window.setTimeout(() => {
            if (this.copiedMessageId === messageId) this.copiedMessageId = null;
          }, 2200);
        })
        .catch(err => {
          console.error('复制失败:', err);
          alert('复制失败，请手动复制内容');
        });
    },

    formatMessage(content) {
      if (!content) return '';

      const cleaned = this.stripSourceLines(String(content).replace(/\r\n/g, '\n').trim());
      const segments = cleaned.split(/(```[\s\S]*?```)/g).filter(Boolean);
      return segments.map(segment => {
        if (segment.startsWith('```') && segment.endsWith('```')) {
          return this.formatCodeBlock(segment);
        }
        return this.formatTextSegment(segment);
      }).join('');
    },

    stripSourceLines(content) {
      return content
        .replace(/^\s*[-*]?\s*(?:文件|来源|参考文档)\s*[:：]\s*.+$/gim, '')
        .replace(/^\s*[-*]?\s*(?:source|sources?)\s*[:：]\s*.+$/gim, '')
        .replace(/^\s*[-*]?\s*(?:file)\s*[:：]\s*.+$/gim, '')
        .replace(/^\s*[-*]?\s*(?:片段|段落)\s*[:：]\s*.+$/gim, '')
        .replace(/^\s*[-*]?\s*(?:excerpt|chunk)\s*[:：]\s*.+$/gim, '')
        .replace(/^\s*[-*]?\s*(?:参考|引用)\s*[:：]\s*.+$/gim, '')
        .replace(/\n{3,}/g, '\n\n')
        .trim();
    },

    formatCodeBlock(block) {
      const match = block.match(/^```([^\n`]*)\n([\s\S]*?)\n?```$/);
      if (!match) {
        return `<p class="ai-paragraph">${this.escapeHtml(block)}</p>`;
      }

      const rawLanguage = (match[1] || 'plaintext').trim().toLowerCase();
      const aliases = { py: 'python', js: 'javascript', ts: 'typescript', html: 'xml', sh: 'bash', shell: 'bash' };
      const language = aliases[rawLanguage] || rawLanguage;
      const code = match[2].replace(/\n$/, '');
      const highlighted = hljs.getLanguage(language)
        ? hljs.highlight(code, { language, ignoreIllegals: true }).value
        : this.escapeHtml(code);
      const displayLang = this.escapeHtml(this.getDisplayLanguage(rawLanguage));
      const codeId = `code_${Math.random().toString(36).slice(2, 11)}`;

      return `<div class="programming-block">
        <div class="programming-header">
          <span class="language-name"><span class="language-symbol" aria-hidden="true">&lt;/&gt;</span>${displayLang}</span>
          <button class="copy-code-btn" type="button" onclick="copyCodeBlock('${codeId}')" title="复制代码" aria-label="复制代码">
            <svg class="copy-icon" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <rect x="8" y="8" width="13" height="13" rx="2"></rect><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"></path>
            </svg>
            <span class="copy-text">复制</span>
          </button>
        </div>
        <div class="programming-content">
          <pre id="${codeId}" class="code-content"><code>${highlighted}</code></pre>
        </div>
      </div>`;
    },

    formatTextSegment(content) {
      const segments = content
        .split(/(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\])/g)
        .filter(Boolean);

      return segments.map(segment => {
        if (this.isDisplayFormulaBlock(segment)) {
          return this.renderFormulaBlock(segment);
        }
        return this.formatTextContent(segment);
      }).join('');
    },

    formatTextContent(content) {
      const normalized = content.replace(/(\|[^\n]*\|)\n\s*\n(?=\s*\|)/g, '$1\n');
      const blocks = normalized.split(/\n{2,}/).map(block => block.trim()).filter(Boolean);
      return blocks.map(block => {
        if (this.isDisplayFormulaBlock(block)) {
          return this.renderFormulaBlock(block);
        }
        const lines = block.split('\n').map(line => line.trim()).filter(Boolean);
        const table = this.renderMarkdownTable(lines);
        if (table) return table;
        if (lines.every(line => line.startsWith('>'))) {
          return `<blockquote class="ai-quote">${lines.map(line => this.formatInlineText(line.replace(/^>\s?/, ''))).join('<br>')}</blockquote>`;
        }
        const firstItem = lines[0]?.match(/^(\d+)\.\s+(.+)$/);
        if (firstItem && lines.slice(1).every(line => !/^\d+\.\s+/.test(line))) {
          const detail = lines.slice(1).map(line => this.formatInlineText(line)).join('<br>');
          return `<ol class="ai-list ai-list-numbered ai-list-block" start="${Number(firstItem[1])}"><li><span class="ai-list-title">${this.formatInlineText(firstItem[2])}</span>${detail ? `<div class="ai-list-detail">${detail}</div>` : ''}</li></ol>`;
        }
        return this.formatTextBlock(block);
      }).join('');
    },

    parseTableRow(line) {
      return line.trim().replace(/^\|/, '').replace(/\|$/, '').split(/(?<!\\)\|/).map(cell => cell.trim().replace(/\\\|/g, '|'));
    },

    renderMarkdownTable(lines) {
      if (lines.length < 2 || !lines[0].includes('|') || !lines[1].includes('|')) return '';
      const headers = this.parseTableRow(lines[0]);
      const separators = this.parseTableRow(lines[1]);
      if (headers.length < 2 || separators.length !== headers.length ||
          !separators.every(cell => /^:?-{3,}:?$/.test(cell)) ||
          !lines.slice(2).every(line => line.includes('|'))) return '';
      const bodyRows = lines.slice(2);
      const head = headers.map(cell => `<th>${this.formatInlineText(cell)}</th>`).join('');
      const body = bodyRows.map(line => {
        const cells = this.parseTableRow(line);
        return `<tr>${headers.map((_, index) => `<td>${this.formatInlineText(cells[index] || '')}</td>`).join('')}</tr>`;
      }).join('');
      return `<div class="ai-table-wrap"><div class="ai-table-toolbar"><span>表格</span><button class="copy-table-btn" type="button" data-copy-table>复制表格</button></div><div class="ai-table-scroll"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div></div>`;
    },

    async handleMessageContentClick(event) {
      const button = event.target.closest('[data-copy-table]');
      if (!button) return;
      const table = button.closest('.ai-table-wrap')?.querySelector('table');
      if (!table) return;
      const plainText = [...table.rows].map(row =>
        [...row.cells].map(cell => cell.textContent.trim()).join('\t')
      ).join('\n');
      try {
        if (navigator.clipboard.write && window.ClipboardItem) {
          await navigator.clipboard.write([new ClipboardItem({
            'text/html': new Blob([table.outerHTML], { type: 'text/html' }),
            'text/plain': new Blob([plainText], { type: 'text/plain' })
          })]);
        } else {
          await navigator.clipboard.writeText(plainText);
        }
        button.textContent = '已复制';
        window.setTimeout(() => { if (button.isConnected) button.textContent = '复制表格'; }, 2000);
      } catch (error) {
        console.error('复制表格失败:', error);
        alert('复制表格失败，请手动选择表格。');
      }
    },

    formatTextBlock(block) {
      const lines = block.split('\n').map(line => line.trim()).filter(Boolean);
      if (!lines.length) return '';

      const htmlParts = [];
      let listType = '';
      let listItems = [];
      let listStart = 1;

      const flushList = () => {
        if (!listItems.length) return;
        const tag = listType === 'ol' ? 'ol' : 'ul';
        const className = listType === 'ol' ? 'ai-list ai-list-numbered' : 'ai-list';
        const start = listType === 'ol' ? ` start="${listStart}"` : '';
        htmlParts.push(`<${tag} class="${className}"${start}>${listItems.join('')}</${tag}>`);
        listType = '';
        listItems = [];
      };

      for (const line of lines) {
        if (this.isDisplayFormulaBlock(line)) {
          flushList();
          htmlParts.push(this.renderFormulaBlock(line));
          continue;
        }

        const heading = line.match(/^(#{1,6})\s+(.+)$/);
        if (heading) {
          flushList();
          const level = Math.min(heading[1].length, 6);
          htmlParts.push(`<h${level} class="ai-title-${level}">${this.formatInlineText(heading[2])}</h${level}>`);
          continue;
        }

        const numbered = line.match(/^(\d+)\.\s+(.+)$/);
        if (numbered) {
          if (listType !== 'ol') {
            flushList();
            listType = 'ol';
            listStart = Number(numbered[1]);
          }
          listItems.push(`<li>${this.formatInlineText(numbered[2])}</li>`);
          continue;
        }

        const bullet = line.match(/^[-*]\s+(.+)$/);
        if (bullet) {
          if (listType !== 'ul') {
            flushList();
            listType = 'ul';
          }
          listItems.push(`<li>${this.formatInlineText(bullet[1])}</li>`);
          continue;
        }

        flushList();
        htmlParts.push(`<p class="ai-paragraph">${this.formatInlineText(line)}</p>`);
      }

      flushList();
      return htmlParts.join('');
    },

    formatInlineText(text) {
      const placeholders = [];
      const storeHtml = (html) => {
        const token = `@@HTML_TOKEN_${placeholders.length}@@`;
        placeholders.push({ token, html });
        return token;
      };

      let working = text || '';

      working = working
        .replace(/`([^`\n]+)`/g, (match, code) => {
          return storeHtml(`<code class="inline-code">${this.escapeHtml(code)}</code>`);
        })
        .replace(/\\\((.+?)\\\)/gs, (match, formula) => {
          return storeHtml(`<span class="formula-inline">${this.renderFormula(formula, false)}</span>`);
        })
        .replace(/(?<!\\)\$(?!\$)(.+?)(?<!\\)\$(?!\$)/gs, (match, formula) => {
          return storeHtml(`<span class="formula-inline">${this.renderFormula(formula, false)}</span>`);
        });

      let html = this.escapeHtml(working)
        .replace(/\*\*(.+?)\*\*/g, '<strong class="ai-bold">$1</strong>')
        .replace(/\*(.+?)\*/g, '<em class="ai-italic">$1</em>')
        .replace(/\\\$/g, '$');

      html = this.highlightImportantText(html);

      placeholders.forEach(({ token, html: fragment }) => {
        html = html.split(token).join(fragment);
      });

      return html;
    },

    isDisplayFormulaBlock(block) {
      const trimmed = (block || '').trim();
      return /^\$\$[\s\S]+?\$\$$/.test(trimmed) || /^\\\[[\s\S]+?\\\]$/.test(trimmed);
    },

    highlightImportantText(html) {
      if (!html) return html;

      let result = html;
      result = result.replace(
        /((?:答案|结论|核心结论|重点|关键词|姓名|名称|标题|时间|日期|电话|邮箱|学校|专业|岗位|公司|结果|编号|地址|作者|金额|得分|所有者|负责人|职位)[：:]\s*)([^<，。；\n]{1,24})/g,
        '$1<strong class="ai-bold">$2</strong>'
      );
      result = result.replace(
        /(^|[，。；\s])((?:这份|该|此|这位|该位|这个|该简历|这份简历)[^，。；\n]{0,10}?(?:是|为))([^<，。；\n]{1,12})(的?)(?=[，。；\n]|$)/g,
        '$1$2<strong class="ai-bold">$3</strong>$4'
      );
      result = result.replace(
        /(^|[，。；\s])((?:最重要的是|核心是|重点是|关键是))([^<，。；\n]{1,18})(?=[，。；\n]|$)/g,
        '$1$2<strong class="ai-bold">$3</strong>'
      );

      return result;
    },

    renderFormulaBlock(block) {
      const formula = this.unwrapFormulaBlock(block);
      return `<div class="formula-block">${this.renderFormula(formula, true)}</div>`;
    },

    unwrapFormulaBlock(block) {
      const trimmed = (block || '').trim();
      if (trimmed.startsWith('$$') && trimmed.endsWith('$$')) {
        return trimmed.replace(/^\$\$\s*/, '').replace(/\s*\$\$$/, '').trim();
      }
      if (trimmed.startsWith('\\[') && trimmed.endsWith('\\]')) {
        return trimmed.replace(/^\\\[\s*/, '').replace(/\s*\\\]$/, '').trim();
      }
      return trimmed;
    },

    renderFormula(formula, displayMode = false) {
      try {
        return katex.renderToString((formula || '').trim(), {
          throwOnError: false,
          strict: 'ignore',
          displayMode
        });
      } catch (error) {
        console.error('公式渲染失败:', error);
        const className = displayMode ? 'formula-fallback display' : 'formula-fallback';
        return `<span class="${className}">${this.escapeHtml(formula)}</span>`;
      }
    },

    getDisplayLanguage(lang) {
      const languageMap = {
        'javascript': 'JavaScript',
        'js': 'JavaScript',
        'typescript': 'TypeScript',
        'ts': 'TypeScript',
        'python': 'Python',
        'py': 'Python',
        'java': 'Java',
        'c': 'C',
        'cpp': 'C++',
        'csharp': 'C#',
        'cs': 'C#',
        'php': 'PHP',
        'ruby': 'Ruby',
        'go': 'Go',
        'rust': 'Rust',
        'swift': 'Swift',
        'kotlin': 'Kotlin',
        'dart': 'Dart',
        'html': 'HTML',
        'css': 'CSS',
        'scss': 'SCSS',
        'sass': 'Sass',
        'vue': 'Vue',
        'react': 'React',
        'jsx': 'JSX',
        'tsx': 'TSX',
        'sql': 'SQL',
        'json': 'JSON',
        'xml': 'XML',
        'yaml': 'YAML',
        'yml': 'YAML',
        'markdown': 'Markdown',
        'md': 'Markdown',
        'bash': 'Bash',
        'shell': 'Shell',
        'powershell': 'PowerShell',
        'dockerfile': 'Dockerfile',
        'nginx': 'Nginx',
        'apache': 'Apache',
        'plaintext': '纯文本',
        'text': '纯文本',
        'code': '代码'
      };
      return languageMap[lang] || lang.toUpperCase();
    },

    escapeHtml(text) {
      const div = document.createElement('div');
      div.textContent = text;
      return div.innerHTML;
    },

    copyCode(button) {
      const codeBlock = button.closest('.code-block');
      const codeContent = codeBlock.querySelector('.code-content code').textContent;
      navigator.clipboard.writeText(codeContent)
        .then(() => {
          button.textContent = '已复制';
          setTimeout(() => {
            button.textContent = '复制';
          }, 2000);
        })
        .catch(err => console.error('复制失败:', err));
    },

    copyCodeBlock(codeId) {
      const codeElement = document.getElementById(codeId);
      if (!codeElement) return;
      
      const codeContent = codeElement.textContent;
      navigator.clipboard.writeText(codeContent)
        .then(() => {
          // 鎵惧埌澶嶅埗鎸夐挳骞舵洿鏂扮姸鎬?
          const button = codeElement.closest('.programming-block').querySelector('.copy-code-btn');
          const copyText = button.querySelector('.copy-text');
          const originalText = copyText.textContent;
          
          copyText.textContent = '已复制';
          button.classList.add('is-copied');
          button.title = '已复制';
          button.setAttribute('aria-label', '已复制');
          
          setTimeout(() => {
            copyText.textContent = originalText;
            button.classList.remove('is-copied');
            button.title = '复制代码';
            button.setAttribute('aria-label', '复制代码');
          }, 2000);
        })
        .catch(err => {
          console.error('复制失败:', err);
          alert('复制失败，请手动选择代码进行复制');
        });
    },

    formatFileSize(bytes) {
      if (bytes < 1024) return `${bytes} B`;
      if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
      return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    },

    formatUploadTime(timeStr) {
      if (timeStr === '系统预设') return timeStr;
      try {
        return new Date(timeStr).toLocaleString('zh-CN');
      } catch {
        return timeStr;
      }
    },

    toggleProfile() {
      this.isProfileVisible = !this.isProfileVisible;
    },

    showDeleteConfirmation(title, message, warning, action, params, buttonText = '删除') {
      this.deleteDialogTitle = title;
      this.deleteDialogMessage = message;
      this.deleteDialogWarning = warning;
      this.deleteAction = action;
      this.deleteParams = params;
      this.deleteButtonText = buttonText;
      this.showDeleteDialog = true;
    },

    hideDeleteDialog() {
      this.showDeleteDialog = false;
      this.deleteAction = null;
      this.deleteParams = null;
      this.deleteButtonText = '删除';
    },

    async confirmDelete() {
      if (this.deleteAction && typeof this[this.deleteAction] === 'function') {
        await this[this.deleteAction](this.deleteParams);
      }
      this.hideDeleteDialog();
    },

    handleLogout() {
      this.showDeleteConfirmation(
        '退出登录',
        '确定要退出当前账户吗？',
        '退出后需要重新登录才能继续使用。',
        'performLogout',
        null,
        '退出'
      );
    },

    async performLogout() {
      try {
        await accountApi.logout();
        localStorage.removeItem('isAuthenticated');
        localStorage.removeItem('user');
        this.$router.push('/login');
      } catch (error) {
        console.error('退出登录失败：', error);
        alert('退出登录失败，请重试。');
      }
    }
  }
};
</script>

<style src="../styles/chat.css"></style>

