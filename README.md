# Askora · 问津

Askora 是一个面向个人知识管理的智能问答系统。用户可以直接与 Askora 对话，也可以上传文档建立自己的知识库，让回答结合检索到的文档片段。项目采用 Vue 3 前端与 Django 后端：账号接口使用 Django REST Framework，对话与知识库接口使用 Django 视图。当前版本重点实现了账号隔离、文档检索增强问答、流式输出和富文本回复。

> 当前版本适合本地运行与功能演示。生产部署前请先完成文末的安全与持久化改造。

## 核心功能

| 模块 | 已实现能力 |
| --- | --- |
| 账号 | 注册、登录、退出、会话认证、CSRF 保护、基础个人信息展示 |
| 智能对话 | 流式模型调用（Chat Completions）、普通/深度思考切换、SSE 流式响应、逐字显示、回答计时、停止生成、失败重试 |
| 会话 | 新建、切换、搜索、删除；支持导出 Markdown、TXT、JSON、DOCX、PDF；可复制或重新编辑用户消息，编辑前会话保留副本 |
| 知识库 | 上传 TXT、MD、PDF、DOCX；文档切分、关键词检索；配置独立 Embedding 服务后可使用 FAISS 向量检索 |
| 文件 | 知识库文件持久保存并可预览、打开或下载；聊天附件只用于当前消息，不进入长期知识库 |
| 回复展示 | Markdown 列表和表格、代码高亮与复制、数学公式渲染、表格富文本复制 |

聊天附件每条最多 5 个，每个文件不超过 20 MB。知识库文件单个不超过 20 MB。会话和知识库文件按用户 ID 分目录保存；接口只访问当前登录账号的数据。

## 项目亮点

- **多用户数据隔离**：`service_registry.py` 按 `user_id` 分配独立的 `ChatService` 实例与存储目录；接口层只从 `request.user.id` 定位数据，客户端无法指定他人目录；`chat_api/tests.py` 覆盖匿名访问、CSRF 与跨账号越权读取。
- **流式对话体验**：后端用 `StreamingHttpResponse` 推送 `start / delta / done / error` 四类 SSE 事件；前端用 `fetch` + `AbortController` 读取流，配合 `typewriter.js` 队列把分片按打字节奏显示，支持"停止生成"和"失败重试"。
- **并发请求保护**：同一账号只允许一条回答同时生成；新页面读取当前会话，不会自动创建会话打断正在生成的回答。并发请求被拒绝时，前端撤回临时消息并保留输入草稿。
- **可选深度思考**：新页面默认开启 DeepSeek 推理模式，也可在输入框关闭；等待时显示轮换提示与进度动画，回答上方显示用时，点击可展开模型实际返回的思考过程。默认推理力度为 `low`，可通过 `DEEPSEEK_REASONING_EFFORT=high` 提高推理力度。普通模式只记录回答总用时，不产生可展开的推理内容；旧记录未保存的用时与思考过程无法补回。
- **可降级的文档检索**：默认走关键词检索；配置 Embedding 凭据后用 FAISS 构建向量索引，构建失败自动降级回关键词检索。接口将来源元数据与回答分开返回。
- **消息编辑分支**：编辑历史用户消息时保留"编辑前"会话副本，并从该消息位置生成新分支，不破坏原有对话。
- **富文本回复**：Markdown 列表/表格、Highlight.js 代码高亮与一键复制、KaTeX 公式、表格富文本复制；会话支持新建、切换、搜索、删除、导出。
- **文件边界清晰**：知识库文件持久化并按账号隔离；聊天附件只进入当前请求上下文，刷新页面后不再保留原文件。上传走扩展名白名单和大小校验。

## 技术栈

| 层次 | 技术 | 用途 |
| --- | --- | --- |
| 前端 | Vue 3、Vue Router 4、Vue CLI 5、Axios | 页面、路由和 API 调用 |
| 内容展示 | Highlight.js、KaTeX | 代码高亮和公式渲染 |
| 后端 | Django 5.2+、Django REST Framework | Django 视图提供对话、知识库与 SSE 接口；DRF 用于账号接口 |
| 模型接入 | OpenAI Python SDK、DeepSeek API | 兼容 Chat Completions 的模型调用与流式输出 |
| 文档检索 | LangChain、FAISS（可选）、PyPDF2、docx2txt | 文档解析、切分与检索 |
| 数据存储 | SQLite、按用户隔离的本地 JSON 与文件目录 | 账号数据、聊天记录和知识库文件 |

依赖的实际版本以 [`backend/requirements.txt`](backend/requirements.txt) 和 [`frontend/package-lock.json`](frontend/package-lock.json) 为准。

## 系统流程

```mermaid
flowchart LR
    U[用户浏览器] --> V[Vue 页面与组件]
    V --> A[Django API / 会话认证]
    A --> S[用户专属 ChatService]
    S --> K[文档解析与检索]
    S --> D[DeepSeek API]
    D -- SSE 分片 --> A
    A -- SSE 事件 --> V
    S --> F[用户专属聊天与知识库文件]
```

发送消息时，后端按当前用户读取知识库并检索相关片段，再向模型发起请求。模型返回的分片通过 SSE 传给浏览器；前端以打字节奏显示内容。聊天框临时附件只加入这一条请求的上下文。详细设计见 [架构说明](docs/ARCHITECTURE.md)，接口约定见 [API 文档](docs/API.md)。

## 目录结构

```text
My_project/
├── backend/
│   ├── accounts/                 # 注册、登录、退出与用户信息
│   ├── chat_api/
│   │   ├── chat_service.py       # 对话、检索、流式生成与会话持久化
│   │   ├── service_registry.py   # 按用户 ID 获取独立服务实例
│   │   ├── views.py, urls.py     # HTTP / SSE 接口
│   │   └── tests.py              # 接口与隔离测试
│   └── backend/settings.py      # Django 本地配置
├── frontend/
│   ├── src/components/chat/      # 侧栏、消息、输入、知识库、文件预览
│   ├── src/views/                # 登录、注册、重置密码、聊天页面
│   ├── src/services/             # 账号 API、聊天 API、SSE 读取
│   ├── src/styles/               # 设计变量与页面样式
│   └── tests/                    # 前端交互单元测试
├── docs/                         # 架构与接口文档
└── README.md
```

## 本地运行

推荐 Python 3.11 或 3.12、Node.js 20。前后端分别运行在 `127.0.0.1:8000` 和 `127.0.0.1:8080`，开发服务器将 `/api` 代理到后端。

1. 在项目根目录创建 `.env`，填入自己的密钥：

   ```dotenv
   DEEPSEEK_API_KEY=请填写你的密钥
   DEEPSEEK_BASE_URL=https://api.deepseek.com
   DEEPSEEK_CHAT_MODEL=deepseek-flash
   DEEPSEEK_REASONING_EFFORT=low
   ```

   `low` 通常更快；复杂问题需要更充分推理时可改为 `high`。关闭输入框中的“深度思考”可使用普通模式，以缩短等待时间。

   向量检索是可选项。没有独立的 Embedding 服务时，知识库使用关键词检索；需要向量检索时再配置 `EMBEDDING_API_KEY`、`EMBEDDING_BASE_URL` 和 `EMBEDDING_MODEL`。不要将真实密钥提交到仓库。

2. 启动后端：

   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   # macOS / Linux: source .venv/bin/activate
   python -m pip install -r requirements.txt
   python manage.py migrate
   python manage.py runserver 127.0.0.1:8000
   ```

3. 在另一个终端启动前端：

   ```bash
   cd frontend
   npm ci
   npm run serve
   ```

访问 `http://127.0.0.1:8080`，注册账号后即可使用。

## 验证命令

```bash
cd backend
python manage.py test accounts chat_api

cd ../frontend
npm test
npm run lint -- --no-fix
npm run build
```

当前测试覆盖账号数据隔离、CSRF、临时附件、消息编辑、SSE 分片、停止与重试，以及前端逐字显示队列。

## 关键实现说明

**用户隔离如何落地**：登录采用 Django Session，写请求校验 `X-CSRFToken`。`get_chat_service(user_id)` 用线程锁缓存"用户 → 服务实例"映射，每个实例绑定到 `backend/storage/users/<id>/`，会话 JSON 与知识库索引都在这个目录内。接口从不读取客户端传来的用户标识，因此不同账号之间互不可见。

**SSE 流式链路**：`send_message_stream` 把模型返回的文本分片包装成 `event: delta` 帧，设置 `Cache-Control: no-cache` 和 `X-Accel-Buffering: no` 避免代理缓冲。前端 `chatStream.js` 按 `\r\n\r\n` 拆帧、解析 `event/data` 字段；`typewriter.js` 把已到达的分片排队，按固定节奏写出，并暴露 `drain()` 与 `cancel()` 供"等队列排空后同步最终消息"和"停止生成"使用。

**检索与降级**：知识库支持 TXT、MD、PDF、DOCX，切分后建立关键词索引。如果 `.env` 配置了 `EMBEDDING_API_KEY` 等变量，则调用 `OpenAIEmbeddings` 构建 FAISS 向量索引；构建异常或凭据缺失时退回关键词检索，界面会显示当前使用的检索模式。

**失败重试与编辑分支**：模型调用失败时会话里保留失败记录；重试会替换当前失败的问题与回答，而不是追加重复条目。编辑历史消息时先保存编辑前的会话副本，再从被编辑消息处生成新分支。

## 设计取舍与当前边界

- **数据范围**：知识库按账号隔离；它是该账号各会话可使用的长期资料，不是所有账号共享的公共库。
- **检索策略**：默认关键词检索，向量检索需要单独配置 Embedding 服务。检索结果用于辅助回答，模型输出仍需用户核对。
- **存储方式**：聊天记录和知识库索引目前使用本地 JSON/文件与进程内服务实例，适合单机演示；多进程或多人并发部署需要数据库事务、共享索引和对象存储。
- **来源展示**：接口已返回检索来源元数据，当前聊天界面尚未展示可点击的引用列表；回答中的事实仍需用户核对。
- **安全配置**：当前 Django 配置面向本地开发；密码重置仅校验用户名和邮箱，尚未加入邮箱一次性验证链接。公网部署前需要完善密码重置、密钥管理、HTTPS、限流和生产配置。

本仓库不包含 `.env`、SQLite 数据库、用户上传文件、虚拟环境、`node_modules` 或构建产物。
