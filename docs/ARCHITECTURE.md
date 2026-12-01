# 架构说明

本文描述当前本地演示版的实现，便于理解模块边界、关键流程和后续扩展点。

## 模块边界

| 模块 | 职责 |
| --- | --- |
| `frontend/src/views/` | 页面路由与跨组件状态；`HomeView.vue` 协调会话、知识库和预览 |
| `frontend/src/components/chat/` | 侧栏、消息列表、输入区、知识库弹窗、文件预览等界面单元 |
| `frontend/src/services/` | Axios API 封装、CSRF Token 获取、基于 `fetch` 的 SSE 读取 |
| `frontend/src/utils/typewriter.js` | 将网络分片排队，按固定节奏逐步显示；支持排空和取消 |
| `frontend/src/styles/` | Askora 设计变量、认证表单与聊天页面样式 |
| `backend/accounts/` | Django 用户注册、登录、退出和基础用户信息 |
| `backend/chat_api/views.py` | HTTP 入参校验、文件读取、JSON 与 SSE 响应 |
| `backend/chat_api/chat_service.py` | 对话状态、文档解析、检索、模型调用和本地持久化 |
| `backend/chat_api/service_registry.py` | 为每个用户 ID 分配独立存储目录和服务实例 |

## 一次问答的执行顺序

```mermaid
sequenceDiagram
    participant User as 浏览器
    participant Vue as Vue 聊天页
    participant API as Django API
    participant Chat as ChatService
    participant Model as DeepSeek

    User->>Vue: 输入问题与可选附件
    Vue->>API: POST /api/send-message-stream/
    API->>Chat: 按登录用户读取服务实例
    Chat->>Chat: 检索个人知识库并构造上下文
    Chat->>Model: Chat Completions, stream=true
    Model-->>Chat: 内容分片
    Chat-->>API: start / delta / done 事件
    API-->>Vue: SSE 文本流
    Vue-->>User: 逐字显示并更新会话
```

前端使用 `AbortController` 停止读取；后端在流关闭时释放处理状态，并保存已生成的部分答案。生成失败后，重试会替换当前失败的问题与回答，避免在同一会话里重复堆积。

## 文档的两个作用域

1. **个人知识库**：只有“知识库管理”上传的文件会持久保存、切分并用于之后的检索。每个用户拥有独立目录。
2. **单条聊天附件**：发送时解析并加入当前请求的上下文；原始附件不进入知识库。页面刷新后无法再次打开该临时原文件。

支持 TXT、MD、PDF、DOCX。知识库默认使用关键词检索；若配置独立的 Embedding 凭据，则构建 FAISS 向量检索器，失败时退回关键词检索。接口将文档来源元数据与回答分开返回；当前页面支持从知识库打开文件，但尚未在回答下方展示来源引用。

## 账号与数据隔离

聊天和知识库接口要求登录。后端从 `request.user.id` 定位 `backend/storage/users/<id>/`，不接受客户端指定的用户目录。登录状态采用 Django Session，写操作使用 CSRF Token。

```text
backend/storage/users/<id>/
├── chat_sessions.json
└── knowledge_base/
    ├── index.json
    ├── files/
    └── texts/
```

编辑旧消息时，服务保留一份“编辑前”会话副本，再从被编辑消息的位置生成新分支。

## 当前取舍与后续改造

- `ChatService` 在进程内缓存“当前会话”，聊天与知识库元数据写入本地 JSON。此方案便于本地演示；多标签页并发或多后端进程需要数据库事务、显式 `chat_id` 和共享存储。
- 每次更新文档可能重建向量索引。文档规模增大后可改为后台索引任务与增量更新。
- 现有密码重置仅核对账号信息；公开部署前应改为邮箱一次性验证链接，并增加限流。
- Django 当前使用本地开发配置。生产环境应从环境变量读取密钥，关闭 `DEBUG`，启用 HTTPS 与安全 Cookie，并运行部署检查。
