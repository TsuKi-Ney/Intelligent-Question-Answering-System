# API 约定

开发环境的前端请求 `/api`，Vue 开发服务器将其代理到 Django 的 `127.0.0.1:8000`。登录使用 Session Cookie；聊天与知识库接口要求已登录。前端为写请求附带 `X-CSRFToken`；Django 对已登录的聊天与知识库写接口校验 CSRF。登录、注册和重置密码属于匿名可访问的账号入口。

## 账号接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/api/accounts/csrf/` | 获取 CSRF Token 并设置 Cookie |
| POST | `/api/accounts/register/` | 注册并登录 |
| POST | `/api/accounts/login/` | 登录 |
| POST | `/api/accounts/logout/` | 退出 |
| GET | `/api/accounts/user/` | 获取当前用户基本信息 |
| POST | `/api/accounts/reset-password/` | 演示版仅核对用户名和邮箱后重置密码；尚未实现邮箱令牌验证，不适合公网使用 |

## 对话接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| POST | `/api/send-message-stream/` | 流式发送消息，推荐聊天页使用 |
| POST | `/api/send-message/` | 非流式兼容接口 |
| POST | `/api/edit-message/` | 非流式编辑接口；聊天页编辑走流式接口 |
| POST | `/api/new-chat/` | 新建会话 |
| GET | `/api/get-chat-sessions/` | 获取当前账号的会话列表 |
| POST | `/api/load-chat-session/` | 根据 `chat_id` 加载会话 |
| POST | `/api/delete-chat-session/` | 删除指定会话 |
| POST | `/api/search-messages/` | 搜索聊天消息 |
| POST | `/api/export-chat/` | 导出会话文件 |
| GET | `/api/get-export-formats/` | 获取可用导出格式 |

`POST /api/export-chat/` 的 JSON 请求体可传 `chat_id` 与 `format`；`format` 支持 `md`、`txt`、`json`、`docx`、`pdf`，省略时导出 Markdown。

### 流式请求

`POST /api/send-message-stream/` 使用 `multipart/form-data`，主要字段如下：

| 字段 | 说明 |
| --- | --- |
| `question` | 本次问题，必填 |
| `files` | 本条消息的临时附件，可重复传入，最多 5 个 |
| `attachment_ids` | 与附件位置对应的 JSON 数组，用于前端预览标识 |
| `retry` | 失败后重试时传 `true` |
| `edit_message_id` | 编辑旧用户消息时传其消息 ID |
| `thinking` | 传 `true` 时启用 DeepSeek 推理模式；默认 `false` |

仅发送问题时也可使用 JSON 请求体；`retry` 和 `edit_message_id` 当前从表单字段读取，重试与编辑应使用 `multipart/form-data`。响应类型是 `text/event-stream`：

```text
event: start
data: {"chat_id":"chat_...","messages":[...]}

event: delta
data: {"delta":"回答片段"}

event: done
data: {"answer":"完整回答","messages":[...],"sources":[]}
```

普通模式的事件顺序通常为 `start`、多个 `delta`、`done`；深度思考模式还会在正文前发送多个 `reasoning_delta`（思考片段）和一个 `reasoning_done`（思考用时秒数）。生成失败时发送 `error`。思考过程与正文分别保存在助手消息的 `reasoning_content` 和 `content` 字段。前端读取到 `done` 后，仍会等逐字显示队列排空再同步最终消息，避免整段答案突然跳出。停止请求时前端中断连接，后端保存已经生成的部分内容。

## 知识库与文件

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/api/get-knowledge-base/` | 列出当前账号的知识库文件 |
| POST | `/api/upload-to-knowledge-base/` | 上传并索引文件，字段名 `file` |
| POST | `/api/remove-from-knowledge-base/` | 按 `file_id` 删除文件 |
| GET | `/api/view-source-file/` | 打开或下载有权限的源文件 |
| GET | `/api/preview-file/` | 获取文本预览 |
| POST | `/api/preview-chat-attachment/` | 上传当前页面的临时附件并获取文本预览 |

文件大小与类型限制由后端校验。接口始终按当前登录用户定位存储目录，客户端不能通过传入其他用户 ID 读取文件。

后端还保留 `/api/clear-chat/`、`/api/upload-file/` 和 `/api/uploaded-files/` 兼容端点；当前聊天页分别使用 `/api/new-chat/`、`/api/upload-to-knowledge-base/` 和 `/api/get-knowledge-base/`。
