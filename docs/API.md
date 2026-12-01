# API 约定

开发环境的前端请求 `/api`，Vue 开发服务器将其代理到 Django 的 `127.0.0.1:8000`。登录使用 Session Cookie；除登录、注册和获取 CSRF Token 等账号入口外，聊天相关接口均要求已登录。写请求需要 `X-CSRFToken`。

## 账号接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/api/accounts/csrf/` | 获取 CSRF Token 并设置 Cookie |
| POST | `/api/accounts/register/` | 注册并登录 |
| POST | `/api/accounts/login/` | 登录 |
| POST | `/api/accounts/logout/` | 退出 |
| GET | `/api/accounts/user/` | 获取当前用户基本信息 |
| POST | `/api/accounts/reset-password/` | 当前演示版重置入口；尚未实现邮箱令牌验证 |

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

### 流式请求

`POST /api/send-message-stream/` 使用 `multipart/form-data`，主要字段如下：

| 字段 | 说明 |
| --- | --- |
| `question` | 本次问题，必填 |
| `files` | 本条消息的临时附件，可重复传入，最多 5 个 |
| `attachment_ids` | 与附件位置对应的 JSON 数组，用于前端预览标识 |
| `retry` | 失败后重试时传 `true` |
| `edit_message_id` | 编辑旧用户消息时传其消息 ID |

没有附件时也可使用 JSON 请求体。响应类型是 `text/event-stream`：

```text
event: start
data: {"chat_id":"chat_...","messages":[...]}

event: delta
data: {"delta":"回答片段"}

event: done
data: {"answer":"完整回答","messages":[...],"sources":[]}
```

事件顺序通常为 `start`、多个 `delta`、`done`；生成失败时发送 `error`。前端读取到 `done` 后，仍会等逐字显示队列排空再同步最终消息，避免整段答案突然跳出。停止请求时前端中断连接，后端保存已经生成的部分内容。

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
