# 02 — 前后端 REST API 契约（v2.2）

本文件是 **C（后端 FastAPI）** 与 **D（前端 Vue 3）** 之间的唯一接口契约。

- **后端地址**：`http://localhost:8000`
- **接口前缀**：`/api`（前端 Vite 代理 `/api` 与 `/covers` 到 `http://localhost:8000`）
- **静态封面路径**：`/covers/<文件名>`（如 `/covers/1.jpg`、`/covers/981.webp`，由 FastAPI `StaticFiles(directory=COVERS_DIR)` 提供）
- **评分制**：全站统一 **5 星制（`0.0 ~ 5.0`）**
- **响应方式**：全部为普通 JSON 同步响应（**不使用 SSE 流式输出**）
- **错误响应格式**：HTTP `400 / 401 / 403 / 404 / 409 / 422 / 429 / 500`，Body 为 `{ "detail": "人类可读的错误原因描述" }`

---

## 一、通用复用数据结构

### 1. `BookCard`（列表 / 推荐 / 榜单 / 搜索 / 聊天卡片统一返回）
```json
{
  "id": 1,
  "title": "\"笨办法\"学Python",
  "author": "Zed A.Shaw",
  "publisher": "人民邮电出版社",
  "publish_year": 2014,
  "isbn": "9787115350541",
  "rating": 3.5,
  "rating_count": 4,
  "weighted_score": 3.8250,
  "category": "编程",
  "summary": "本书是一本Python入门书籍，适合对计算机了解不多，没有学过编程，但对编程感兴趣的读者学习使用……",
  "cover_url": "/covers/1.jpg",
  "source_url": "https://neodb.social/book/6vxqyz8cUUJTwKLeZ5H7Ot",
  "in_shelf": false,
  "match_score": 0.8742,
  "reason": "PySpark ALS 预测星级 4.5 ★，与你书架偏好高度契合"
}
```
> **封面路径规则**：`cover_url` 由后端根据数据库 `cover_path`（例如 `covers/981.webp`）提取文件名拼成 `"/covers/981.webp"`；前端若图片加载失败，自动降级为 `BookCover.vue` 精装书封样式。

### 2. `BookReviewItem`（详情页真实短评）
```json
{
  "id": 12,
  "star": 4,
  "vote_count": 5,
  "review_date": "2015-08-24",
  "comment": "很好的手把手新手编程体验书，能快速消除对编程的恐惧感……"
}
```

### 3. `UserInfo`
```json
{
  "id": 1,
  "dataset_user_id": 865,
  "username": "编程与投资读者",
  "persona": "偏爱编程技术、投资理财与经典名著（真实用户 #865）",
  "liked_tags": "编程|投资|经典名著",
  "shelf_count": 8,
  "created_at": "2026-12-28 09:30:00"
}
```

---

## 二、接口总览清单（共 19 个）

| # | Method | 路径 | 说明 |
| --- | --- | --- | --- |
| 1 | `GET` | `/api/health` | 健康检查（书量、向量、ALS 数据状态） |
| 2 | `GET` | `/api/users` | 仅返回当前读者（需登录） |
| 3 | `POST` | `/api/users` | 注册兼容路径，密码必填，不允许按昵称切换 |
| 4 | `GET` | `/api/books/categories` | 获取全部 26 个主类目及各自书量 |
| 5 | `GET` | `/api/books/recommendations` | 首页三路融合推荐（支持“换一批”与 `exclude_ids`） |
| 6 | `GET` | `/api/books/rankings` | 排行榜（加权星级 / 均星 / 热度，可按类目筛选） |
| 7 | `GET` | `/api/books/analytics` | 获取 PySpark 统计与 ALS 模型评估 JSON |
| 8 | `GET` | `/api/books/search` | 关键词/语义混合检索（传 `user_id` 时记录搜索历史） |
| 9 | `GET` | `/api/books/{book_id}` | 图书详情 + 真实高赞短评（Top-5）+ ALS Top-6 相似书 |
| 10 | `GET` | `/api/shelf` | 获取用户收藏书架列表 |
| 11 | `POST` | `/api/shelf` | 手动加入书架（幂等） |
| 12 | `DELETE` | `/api/shelf/{book_id}` | 从书架移除 |
| 13 | `GET` | `/api/chat/history` | 获取用户某会话的历史消息 |
| 14 | `POST` | `/api/chat` | 发送对话消息给 AI 导读 Agent |
| 15 | `GET` | `/api/auth/me` | 检查当前会话 |
| 16 | `POST` | `/api/auth/register` | 新建账号并签发一次性恢复码 |
| 17 | `POST` | `/api/auth/login` | 核验密码并设置 Cookie |
| 18 | `POST` | `/api/auth/logout` | 撤销当前会话 |
| 19 | `POST` | `/api/auth/reset-password` | 凭恢复码更换密码 |

> **路由顺序铁律（C 必看）**：`/api/books/categories`、`/recommendations`、`/rankings`、`/analytics`、`/search` **必须注册在 `/api/books/{book_id}` 之前**。

---

## 三、接口详细规范与 JSON 示例

### 1. `GET /api/health`
```json
{
  "status": "ok",
  "book_count": 2025,
  "vectors_loaded": true,
  "vector_count": 2025,
  "als_available": true,
  "llm_model": "deepseek-flash",
  "embedding_model": "BAAI/bge-large-zh-v1.5"
}
```

### 2. `GET /api/users`

需要登录。响应 `{"users":[UserInfo]}` 中只有当前用户，页面初始化请使用第 15 个接口。

### 3. `POST /api/users`

注册的兼容路径，入参和返回值见第 16 个接口。仅提交昵称会收到 422。重名返回 409，不会取得已有读者的账号。

### 4. `GET /api/books/categories`
```json
{
  "categories": [
    { "category": "编程", "count": 331 },
    { "category": "青春文学", "count": 323 },
    { "category": "推理", "count": 308 }
  ]
}
```

### 5. `GET /api/books/recommendations`
- Query：`user_id`（int，必填）、`limit`（默认 `12`，范围 `1~30`）、`exclude_ids`（可选，逗号分隔的 `work_id`，用于“换一批”）。
- 响应 `200`：
```json
{
  "user_id": 1,
  "strategy": "als_vector_hybrid",
  "profile_summary": {
    "shelf_count": 8,
    "top_categories": ["编程", "投资", "经典名著"],
    "recent_queries": ["Python 编程", "价值投资"],
    "has_als_profile": true
  },
  "books": [ /* BookCard[]，含 match_score 与可解释 reason */ ]
}
```
> `strategy` 取值：`"als_vector_hybrid"` | `"vector_category"` | `"als_only"` | `"category_keyword"` | `"cold_start_popular"`。

### 6. `GET /api/books/rankings`
- Query：`type`（`weighted` | `rating` | `popular`，默认 `weighted`）、`category`（可选，26 类目之一）、`limit`（默认 `20`，最大 `100`）、`user_id`（可选）。
- 响应 `200`：`{ "type": "weighted", "category": null, "books": [ /* BookCard[] */ ] }`

### 7. `GET /api/books/analytics`
- 原样返回 `data/spark_analytics.json`（含 `als_metrics`，结构见 [01-data-schema.md](01-data-schema.md#六pyspark-离线统计与-als-评估契约dataspark_analyticsjson)）。

### 8. `GET /api/books/search`
- Query：`q`（关键词或自然语言）、`category`（可选）、`min_rating`（可选，`0.0 ~ 5.0`）、`mode`（`hybrid` | `keyword`，默认 `hybrid`）、`user_id`（可选；同时有非空 `q` 时记录 `search_history`）、`limit`（默认 `20`，最大 `50`）。
- 响应 `200`：`{ "query": "适合零基础入门的Python书", "mode_used": "hybrid", "total": 12, "books": [ /* BookCard[] */ ] }`

### 9. `GET /api/books/{book_id}`
- Query：`user_id`（可选）。
- 响应 `200`（不存在返回 `404`）：
```json
{
  "book": {
    "id": 1,
    "title": "\"笨办法\"学Python",
    "edition_title": "“笨办法”学Python（第3版）",
    "author": "Zed A.Shaw",
    "publisher": "人民邮电出版社",
    "publish_year": 2014,
    "isbn": "9787115350541",
    "version_count": 1,
    "rating": 3.5,
    "rating_count": 4,
    "weighted_score": 3.8250,
    "category": "编程",
    "summary": "本书是一本Python入门书籍……",
    "description_type": "书目简介（节选）",
    "cover_url": "/covers/1.jpg",
    "source_url": "https://neodb.social/book/6vxqyz8cUUJTwKLeZ5H7Ot",
    "provider": "NeoDB",
    "in_shelf": false
  },
  "reviews": [
    {
      "id": 12,
      "star": 4,
      "vote_count": 5,
      "review_date": "2015-08-24",
      "comment": "很好的手把手新手编程体验书……"
    }
  ],
  "similar_books": [
    {
      "id": 42,
      "title": "Python编程：从入门到实践",
      "author": "Eric Matthes",
      "publisher": "人民邮电出版社",
      "publish_year": 2016,
      "isbn": "9787115428028",
      "rating": 4.4,
      "rating_count": 120,
      "weighted_score": 4.3271,
      "category": "编程",
      "summary": "适合各个层次Python读者的入门经典……",
      "cover_url": "/covers/42.jpg",
      "source_url": "https://neodb.social/book/example",
      "in_shelf": false,
      "match_score": 0.9120
    }
  ]
}
```

### 10. `GET /api/shelf`
- Query：`user_id`（int，必填）。
- 响应 `200`：
```json
{
  "user_id": 1,
  "total": 8,
  "items": [
    {
      "book_id": 1,
      "source": "agent",
      "added_at": "2026-12-28 10:30:00",
      "book": { /* BookCard */ }
    }
  ]
}
```
> `source` 取值：`"seed"`（真实历史初始收藏）| `"manual"`（手动点击）| `"agent"`（对话中让 AI 加入）。

### 11. `POST /api/shelf`
- 请求体：`{ "user_id": 1, "book_id": 42, "source": "manual" }`
- 响应 `200`（幂等）：`{ "action": "added", "user_id": 1, "book_id": 42, "title": "Python编程：从入门到实践" }`（或 `"already_exists"`）

### 12. `DELETE /api/shelf/{book_id}`
- Query：`user_id`（int，必填）。
- 响应 `200`：`{ "deleted": true, "user_id": 1, "book_id": 42 }`

### 13. `GET /api/chat/history`
- Query：`user_id`（int，必填）、`session_id`（可选）。
- 响应 `200`：`{ "user_id": 1, "session_id": "sess-user1-default", "messages": [ /* {id, role, content, metadata, created_at} */ ] }`

### 14. `POST /api/chat`（核心接口）
- **请求体**：
```json
{
  "user_id": 2,
  "session_id": "sess-user2-default",
  "message": "把第二本加到我的书架",
  "use_profile": true,
  "history": [
    { "role": "user", "content": "推荐两本好看的推理小说" },
    { "role": "assistant", "content": "为你找到两本高口碑推理：1.《嫌疑人X的献身》 2.《白夜行》" }
  ],
  "last_recommended_books": [
    { "index": 1, "id": 310, "title": "嫌疑人X的献身" },
    { "index": 2, "id": 318, "title": "白夜行" }
  ]
}
```
- **3 种典型响应场景**：
  - **场景 A（需求模糊 → `ask_user` 可点击选项卡片）**：
    ```json
    {
      "session_id": "sess-user2-default",
      "reply": "想看点有意思的书没问题！我先确认一下你此刻的偏好：",
      "ask_user": { "question": "你现在更想读哪个方向？", "options": ["烧脑推理小说", "实用编程入门", "深度中国文学", "轻松绘本随笔"] },
      "recommended_books": [],
      "shelf_updated": [],
      "tool_trace": [{ "tool": "ask_user", "args": { "question": "你现在更想读哪个方向？", "options": ["烧脑推理小说", "实用编程入门", "深度中国文学", "轻松绘本随笔"] }, "summary": "发起偏好追问卡片" }],
      "used_profile": true
    }
    ```
  - **场景 B（需求明确 → 检索并推荐带 `index` 的 `BookCard[]`）**：
    ```json
    {
      "session_id": "sess-user2-default",
      "reply": "结合真实读者口碑，给你精选了这两本高分推理佳作：",
      "ask_user": null,
      "recommended_books": [
        { "index": 1, "id": 310, "title": "嫌疑人X的献身", "author": "东野圭吾", "publisher": "南海出版公司", "publish_year": 2008, "isbn": "9787544241694", "rating": 4.5, "rating_count": 510, "weighted_score": 4.4760, "category": "推理", "summary": "天才数学家石神为了保护母女……", "cover_url": "/covers/310.jpg", "source_url": "https://neodb.social/book/example", "in_shelf": false, "match_score": 0.9310, "reason": "读者短评普遍称赞逻辑严密且情感震撼" }
      ],
      "shelf_updated": [],
      "tool_trace": [
        { "tool": "search_books", "args": { "query": "高口碑 推理小说", "category": "推理", "top_k": 5 }, "summary": "混合检索命中 5 本候选书" },
        { "tool": "get_book_detail", "args": { "book_id": 310 }, "summary": "核验简介与 5 条高赞读者短评" }
      ],
      "used_profile": true
    }
    ```
  - **场景 C（“把第二本加到书架” → `shelf_updated`）**：
    ```json
    {
      "session_id": "sess-user2-default",
      "reply": "已经帮你把第 2 本《白夜行》加入书架啦！回到首页刷新推荐流即可看到变化。",
      "ask_user": null,
      "recommended_books": [],
      "shelf_updated": [{ "book_id": 318, "title": "白夜行", "action": "added" }],
      "tool_trace": [{ "tool": "add_to_shelf", "args": { "book_id": 318 }, "summary": "已将《白夜行》加入用户书架 (added)" }],
      "used_profile": true
    }
    ```

---

### 15 至 19. 读者会话与恢复码

前端和后端同源部署，开发时通过 Vite 转发。所有 POST、DELETE 都带 `X-Shiye-Client: web`，有请求体时发送 JSON。客户端使用浏览器 Cookie，联调脚本请复用同一 HTTP 客户端的 Cookie 容器。不要把密码、会话或恢复码放在 URL、日志和前端持久化存储中。

| 请求 | JSON 字段 | HTTP 200 |
| --- | --- | --- |
| GET /api/auth/me | 无 | `{"user":null}` 表示未登录或过期，否则为 `{"user":UserInfo}` |
| POST /api/auth/register | username、password，可选 persona | `{"user":UserInfo,"created":true,"recovery_code":string}`，需另行登录 |
| POST /api/auth/login | username、password | `{"user":UserInfo}`，设置 `shiye_session` |
| POST /api/auth/logout | 无 | `{"ok":true}`，清理当前 Cookie 及服务端会话 |
| POST /api/auth/reset-password | username、recovery_code、password（新密码） | `{"recovery_code":string}`，立即撤销该账号的全部会话并作废旧码 |

- 用户名经过 NFKC 规范化并去掉首尾空格，1 至 32 个可见字符，区分大小写。密码 8 至 128 个字符，不能全为空白。persona 最多 120 字。
- 恢复码是 32 位随机十六进制字符串，显示时每四位一组。输入时可省略连字符，字母不区分大小写。注册或重置后只返回一次，请提示读者妥善保管。无短信或邮件找回通道。
- 会话有效期 12 小时，Cookie 限定 /api，HttpOnly、SameSite=Strict，HTTPS 下设置 Secure。公网部署必须启用 HTTPS，并正确配置可信反向代理和转发协议。
- 第 2、5、6、8 至 14 个接口需要登录。保留原有 user_id 参数，传值必须与会话一致。未登录或登录失败返回 401，账号不匹配或缺少写入请求头返回 403。恢复码无效返回 400，参数错误返回 422。单进程内，同一来源 IP 的登录、注册和重置合计每分钟最多 30 次，超过返回 429。
- 原始演示账号没有密码，保留其书架和历史，禁止用同名注册接管。测试请先新建个人账号。

## 四、前端联调

启动 FastAPI 后运行前端。首次打开进入 `/login`，从这里进入 `/register` 或 `/forgot-password`。登录后请求个人书架、首页推荐和 AI 导读。未登录时打开个人页面会跳转到登录页。侧栏底部账号菜单支持退出。移动端从左侧抽屉退出。原 Mock 数据仅保留为历史样例，页面统一调用真实后端。

推荐看板位于 `/analytics`，推荐原理演示位于 `/algorithm`。聊天仍支持 `use_profile` 和工具调用记录。
