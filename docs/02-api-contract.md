# 02 — 前后端 REST API 契约（v2.0）

本文件是 **C（后端 FastAPI）** 与 **D（前端 Vue 3）** 之间的唯一接口契约。

- **后端地址**：`http://localhost:8000`
- **接口前缀**：`/api`（前端 Vite 代理 `/api` 与 `/covers` 到 `http://localhost:8000`）
- **静态封面路径**：`/covers/<文件名>`（如 `/covers/1.jpg`、`/covers/981.webp`，由 FastAPI `StaticFiles(directory=COVERS_DIR)` 提供）
- **评分制**：全站统一 **5 星制（`0.0 ~ 5.0`）**
- **响应方式**：全部为普通 JSON 同步响应（**不使用 SSE 流式输出**）
- **错误响应格式**：HTTP `400 / 404 / 422 / 500`，Body 为 `{ "detail": "人类可读的错误原因描述" }`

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

## 二、接口总览清单（共 14 个）

| # | Method | 路径 | 说明 |
| --- | --- | --- | --- |
| 1 | `GET` | `/api/health` | 健康检查（书量、向量、ALS 数据状态） |
| 2 | `GET` | `/api/users` | 获取全部演示/已创建用户列表 |
| 3 | `POST` | `/api/users` | 按昵称切换或新建轻量账号（get-or-create） |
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
```json
{
  "users": [
    { "id": 1, "dataset_user_id": 865, "username": "编程与投资读者", "persona": "偏爱编程技术、投资理财与经典名著（真实用户 #865）", "liked_tags": "编程|投资|经典名著", "shelf_count": 8, "created_at": "2026-12-28 09:30:00" },
    { "id": 2, "dataset_user_id": 1436, "username": "推理悬疑迷", "persona": "钟爱推理悬疑、经典名著与武侠小说（真实用户 #1436）", "liked_tags": "推理|经典名著|武侠小说", "shelf_count": 8, "created_at": "2026-12-28 09:30:00" },
    { "id": 3, "dataset_user_id": 1262, "username": "中国文学读者", "persona": "偏爱中国文学、经典名著与深度叙事（真实用户 #1262）", "liked_tags": "中国文学|经典名著|推理", "shelf_count": 8, "created_at": "2026-12-28 09:30:00" }
  ]
}
```

### 3. `POST /api/users`
请求体：`{ "username": "小明", "persona": "喜欢轻松好读的绘本与随笔" }`
响应 `200`（已存在则 `created: false`）：
```json
{
  "user": { "id": 4, "dataset_user_id": null, "username": "小明", "persona": "喜欢轻松好读的绘本与随笔", "liked_tags": "", "shelf_count": 0, "created_at": "2026-12-28 10:05:00" },
  "created": true
}
```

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

## 四、前端 Mock 切换指引（D 专用）

D 在 `frontend/src/api/client.js` 中通过 `import.meta.env.VITE_USE_MOCK === 'true'` 切换 Mock 与真实后端；Mock 数据必须 100% 遵循本文件 5 星制、26 类目、真实 `BookCard` / `BookReviewItem` 与 3 种 `/api/chat` 场景。

- **默认值注意**：`frontend/src/api/client.js` 在未配置 `VITE_USE_MOCK` 时默认走 Mock（`true`）；与真实 FastAPI 联调时，必须在 `frontend/.env` 设置 `VITE_USE_MOCK=false` 并**重启** `npm run dev`（Vite 仅在启动时读取 `.env`）。
- **读者视角界面与答辩技术入口（方案 B）**：主导航保持面向读者的清爽体验；同时在侧栏低调入口提供独立路由 **`/analytics`（`AnalyticsView.vue`）** 调用 `GET /api/books/analytics` 展示 PySpark/ALS 评估指标，在 `ChatView.vue` 内提供可折叠 **`ToolTrace.vue`（「查看思考过程」）** 展示 `tool_trace` 与 `used_profile`。后端 14 个接口与 `client.js` 契约字段全部完整保留。
