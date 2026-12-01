<template>
<aside class="sidebar" :class="{ collapsed: isSidebarCollapsed }">
      <div class="sidebar-header">
        <h1 v-if="!isSidebarCollapsed" class="brand-title">Askora</h1>
        <button
          class="sidebar-toggle"
          @click="$emit('toggle-sidebar')"
          :title="isSidebarCollapsed ? '打开边栏' : '关闭边栏'"
        >
          <svg class="sidebar-toggle-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
            <rect x="3.5" y="4.5" width="17" height="15" rx="4"></rect>
            <path d="M9 7.5V16.5"></path>
          </svg>
        </button>
      </div>

      <nav class="sidebar-nav">
        <!-- 鍔熻兘鎸夐挳鍖?-->
        <div class="nav-buttons">
          <button class="nav-item new-chat" @click="$emit('new-chat')" title="新聊天">
            <span class="nav-icon-wrap" aria-hidden="true">
              <svg class="nav-svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path d="M4 20H8L18 10C18.5304 9.46957 18.8284 8.75013 18.8284 8C18.8284 7.24987 18.5304 6.53043 18 6C17.4696 5.46957 16.7501 5.17157 16 5.17157C15.2499 5.17157 14.5304 5.46957 14 6L4 16V20Z"></path>
                <path d="M13.5 6.5L17.5 10.5"></path>
              </svg>
            </span>
            <span v-if="!isSidebarCollapsed" class="nav-label">新聊天</span>
          </button>
          <button class="nav-item" @click="$emit('open-search')" title="搜索聊天">
            <span class="nav-icon-wrap" aria-hidden="true">
              <svg class="nav-svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <circle cx="11" cy="11" r="6.5"></circle>
                <path d="M16 16L20 20"></path>
              </svg>
            </span>
            <span v-if="!isSidebarCollapsed" class="nav-label">搜索聊天</span>
          </button>
          <button class="nav-item" @click="$emit('open-knowledge')" title="知识库管理">
            <span class="nav-icon-wrap" aria-hidden="true">
              <svg class="nav-svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <ellipse cx="12" cy="6.5" rx="6.5" ry="2.8"></ellipse>
                <path d="M5.5 6.5V12C5.5 13.55 8.41 14.8 12 14.8C15.59 14.8 18.5 13.55 18.5 12V6.5"></path>
                <path d="M5.5 12V17.5C5.5 19.05 8.41 20.3 12 20.3C15.59 20.3 18.5 19.05 18.5 17.5V12"></path>
              </svg>
            </span>
            <span v-if="!isSidebarCollapsed" class="nav-label">知识库管理</span>
          </button>
          <button class="nav-item" @click="$emit('open-export')" title="导出对话">
            <span class="nav-icon-wrap" aria-hidden="true">
              <svg class="nav-svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path d="M8 4H14L19 9V19C19 19.5523 18.5523 20 18 20H8C7.44772 20 7 19.5523 7 19V5C7 4.44772 7.44772 4 8 4Z"></path>
                <path d="M14 4V9H19"></path>
                <path d="M12 12V18"></path>
                <path d="M9.5 15.5L12 18L14.5 15.5"></path>
              </svg>
            </span>
            <span v-if="!isSidebarCollapsed" class="nav-label">导出对话</span>
          </button>
        </div>

        <!-- 鍘嗗彶鑱婂ぉ鍒楄〃 -->
        <div v-if="!isSidebarCollapsed" class="nav-group">
          <button
            class="group-title group-toggle"
            @click="$emit('toggle-history')"
            :aria-expanded="isHistoryExpanded ? 'true' : 'false'"
            title="展开或收起历史聊天"
          >
            <div class="group-title-content">
              <span class="nav-icon-wrap group-icon-wrap" aria-hidden="true">
                <svg class="nav-svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path d="M7 16.5L4.5 19V7C4.5 5.61929 5.61929 4.5 7 4.5H17C18.3807 4.5 19.5 5.61929 19.5 7V14C19.5 15.3807 18.3807 16.5 17 16.5H7Z"></path>
                  <path d="M8.5 9.5H15.5"></path>
                  <path d="M8.5 12.5H13"></path>
                </svg>
              </span>
              <span class="group-title-label">历史聊天</span>
            </div>
            <span class="group-arrow" :class="{ expanded: isHistoryExpanded }" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path d="M8 10L12 14L16 10"></path>
              </svg>
            </span>
          </button>
          <ul v-show="isHistoryExpanded" class="chat-list">
            <li 
              v-for="session in chatSessions" 
              :key="session.id"
              class="chat-item"
              :class="{ active: session.id === currentChatId }"
              @click="$emit('load-chat', session.id)"
            >
              <div class="chat-item-content">
                <span class="chat-title">{{ session.title }}</span>
                <span class="chat-meta">{{ session.message_count }}条消息</span>
              </div>
              <div class="chat-item-actions">
                <button 
                  @click.stop="$emit('export-chat', session.id)" 
                  class="export-chat-btn"
                  title="导出此对话"
                >
                  <img src="@/images/导出会话记录.png" alt="导出" class="chat-action-icon">
                </button>
                <button 
                  @click.stop="$emit('delete-chat', session.id)" 
                  class="delete-chat-btn"
                  v-if="session.id !== currentChatId"
                  title="删除此对话"
                >
                  <img src="@/images/删除.png" alt="删除" class="delete-icon">
                </button>
              </div>
            </li>
          </ul>
        </div>
      </nav>

      <div class="sidebar-footer">
        <div v-if="!isSidebarCollapsed" class="footer-user-info" @click="$emit('open-profile')">
          <span class="footer-username">{{ user.username }}</span>
          <span class="footer-workspace">Askora</span>
        </div>
        <button class="logout-btn" @click="$emit('logout')" title="退出">
          <img src="@/images/退出.png" alt="退出" class="logout-icon">
          <span v-if="!isSidebarCollapsed" class="logout-label">退出</span>
        </button>
      </div>
    </aside>
</template>

<script>
export default {
  name: "ChatSidebar",
  props: {
    isSidebarCollapsed: Boolean,
    isHistoryExpanded: Boolean,
    chatSessions: { type: Array, default: () => [] },
    currentChatId: { type: String, default: null },
    user: { type: Object, required: true }
  },
  emits: ["toggle-sidebar", "new-chat", "open-search", "open-knowledge", "open-export", "toggle-history", "load-chat", "export-chat", "delete-chat", "open-profile", "logout"]
}
</script>
