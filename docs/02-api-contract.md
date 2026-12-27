# 02 — 前后端 REST API 契约

本文件是 **C（后端 FastAPI）** 与 **D（前端 Vue 3）** 之间的唯一接口契约。

- **后端地址**：`http://localhost:8000`
- **接口前缀**：`/api`（前端通过 Vite dev server 代理 `/api` 到 `http://localhost:8000`）
- **数据格式**：统一 `application/json; charset=utf-8`
- **响应方式**：全部为普通 JSON 同步响应（**不使用 SSE 流式输出**）
- **错误响应格式**（FastAPI 默认）：HTTP `400 / 404 / 422 / 500`，Body 为：
  ```json
  { "detail": "人类可读的错误原因描述" }
  ```

---

## 一、通用复用数据结构

### 1. `BookCard`（列表/推荐/榜单/搜索/聊天卡片统一返回）
```json
{
  "id": 101,
  "title": "深入理解计算机系统（原书第2版）",
  "author": "Randal E. Bryant / David O'Hallaron",
  "publisher": "机械工业出版社",
  "publish_year": 2011,
  "rating": 9.7,
  "rating_count": 1196,
  "weighted_score": 9.4821,
  "category": "计算机",
  "tags": ["计算机系统", "底层原理", "经典教材"],
  "summary": "从程序员视角系统讲解计算机系统的核心概念，串联硬件、汇编、操作系统与网络原理。",
  "cover_url": null,
  "in_shelf": false,
  "match_score": 0.8742,
  "reason": "与你收藏的《计算机程序设计艺术》主题高度相近"
}
```
> 字段说明：`in_shelf`（可选，传了 `user_id` 时返回布尔值）、`match_score`（可选，检索或推荐接口返回）、`reason`（可选，个性化推荐或 Agent 推荐理由）。

### 2. `UserInfo`
```json
{
  "id": 1,
  "username": "科幻硬核控",
  "persona": "偏爱硬科幻、宇宙文明与宏大叙事",
  "shelf_count": 5,
  "created_at": "2026-12-27 16:00:00"
}
```

---

## 二、接口总览清单（共 14 个）

| # | Method | 路径 | 说明 |
| --- | --- | --- | --- |
| 1 | `GET` | `/api/health` | 健康检查（含书库书量、向量是否加载） |
| 2 | `GET` | `/api/users` | 获取全部演示/已创建用户列表 |
| 3 | `POST` | `/api/users` | 按昵称切换或新建轻量账号（get-or-create） |
| 4 | `GET` | `/api/books/categories` | 获取 12 个主类目及各自书量 |
| 5 | `GET` | `/api/books/recommendations` | 首页个性化推荐（支持“换一批”与 `exclude_ids`） |
| 6 | `GET` | `/api/books/rankings` | 排行榜（加权综合 / 评分 / 热度，可按类目筛选） |
| 7 | `GET` | `/api/books/analytics` | 获取 PySpark 馆藏统计分析 JSON |
| 8 | `GET` | `/api/books/search` | 关键词/混合检索（传 `user_id` 时记录搜索历史） |
| 9 | `GET` | `/api/books/{book_id}` | 图书详情 + PySpark MLlib Top-6 相似书 |
| 10 | `GET` | `/api/shelf` | 获取用户收藏书架列表 |
| 11 | `POST` | `/api/shelf` | 手动加入书架（幂等） |
| 12 | `DELETE` | `/api/shelf/{book_id}` | 从书架移除 |
| 13 | `GET` | `/api/chat/history` | 获取用户某会话的历史消息 |
| 14 | `POST` | `/api/chat` | 发送对话消息给 AI 导读 Agent |

> **路由顺序提醒（C 必看）**：FastAPI 中 `/api/books/categories`、`/recommendations`、`/rankings`、`/analytics`、`/search` **必须注册在 `/api/books/{book_id}` 之前**，否则字符串会被当成 `book_id` 解析报错 422。

---

## 三、接口详细规范与 JSON 示例

### 1. `GET /api/health`
响应 `200`：
```json
{
  "status": "ok",
  "book_count": 5000,
  "vectors_loaded": true,
  "vector_count": 5000,
  "llm_model": "deepseek-flash",
  "embedding_model": "BAAI/bge-large-zh-v1.5"
}
```

### 2. `GET /api/users`
响应 `200`：
```json
{
  "users": [
    { "id": 1, "username": "科幻硬核控", "persona": "偏爱硬科幻、宇宙文明与宏大叙事", "shelf_count": 5, "created_at": "2026-12-27 16:00:00" },
    { "id": 2, "username": "计算机学习者", "persona": "关注操作系统、算法与工程实践", "shelf_count": 5, "created_at": "2026-12-27 16:00:00" },
    { "id": 3, "username": "人文历史读者", "persona": "喜欢文学经典、历史传记与社会观察", "shelf_count": 5, "created_at": "2026-12-27 16:00:00" }
  ]
}
```

### 3. `POST /api/users`
请求体：
```json
{ "username": "小明", "persona": "想找轻松好读的悬疑小说" }
```
响应 `200`（若 `username` 已存在则直接返回已有用户，`created: false`）：
```json
{
  "user": { "id": 4, "username": "小明", "persona": "想找轻松好读的悬疑小说", "shelf_count": 0, "created_at": "2026-12-27 17:10:00" },
  "created": true
}
```

### 4. `GET /api/books/categories`
响应 `200`：
```json
{
  "categories": [
    { "category": "计算机", "count": 620 },
    { "category": "文学小说", "count": 580 }
  ]
}
```

### 5. `GET /api/books/recommendations`
- Query：`user_id`（int，必填）、`limit`（int，默认 `12`，范围 `1~30`）、`exclude_ids`（可选，逗号分隔的 `book_id` 字符串，如 `"12,45,88"`，用于“换一批”避免重复）。
- 响应 `200`：
```json
{
  "user_id": 1,
  "strategy": "hybrid_vector_tag",
  "profile_summary": {
    "shelf_count": 5,
    "top_tags": ["硬科幻", "太空歌剧", "宇宙文明"],
    "recent_queries": ["太空歌剧", "阿西莫夫"]
  },
  "books": [
    {
      "id": 205,
      "title": "基地",
      "author": "艾萨克·阿西莫夫",
      "publisher": "江苏凤凰文艺出版社",
      "publish_year": 2012,
      "rating": 9.3,
      "rating_count": 15420,
      "weighted_score": 9.2814,
      "category": "科幻奇幻",
      "tags": ["太空歌剧", "硬科幻", "心理史学"],
      "summary": "在银河帝国衰落前夕，心理史学家创立基地以缩短漫长的黑暗时代。",
      "cover_url": null,
      "in_shelf": false,
      "match_score": 0.9125,
      "reason": "匹配你的收藏偏好与标签「太空歌剧」"
    }
  ]
}
```
> `strategy` 取值：`"hybrid_vector_tag"`（有画像且向量可用）| `"tag_keyword"`（有画像但降级为标签匹配）| `"cold_start_popular"`（新用户冷启动，按贝叶斯综合分兜底）。

### 6. `GET /api/books/rankings`
- Query：`type`（`weighted` | `rating` | `popular`，默认 `weighted`）、`category`（可选，12 主类目之一）、`limit`（默认 `20`，最大 `100`）、`user_id`（可选，用于填充 `in_shelf`）。
- 响应 `200`：
```json
{
  "type": "weighted",
  "category": null,
  "books": [ /* BookCard[] */ ]
}
```

### 7. `GET /api/books/analytics`
- 原样返回 `data/spark_analytics.json`（完整结构见 [01-data-schema.md](01-data-schema.md#六pyspark-离线统计产物契约dataspark_analyticsjson)）。

### 8. `GET /api/books/search`
- Query：`q`（可选，关键词或自然语言描述）、`category`（可选）、`min_rating`（可选，float）、`mode`（`hybrid` | `keyword`，默认 `hybrid`）、`user_id`（可选；若同时有 `user_id` 和非空 `q`，后端自动写入 `search_history`）、`limit`（默认 `20`，最大 `50`）。
- 响应 `200`：
```json
{
  "query": "像三体一样宏大的科幻",
  "mode_used": "hybrid",
  "total": 12,
  "books": [ /* BookCard[] */ ]
}
```

### 9. `GET /api/books/{book_id}`
- Query：`user_id`（可选）。
- 响应 `200`（若不存在返回 `404`）：
```json
{
  "book": {
    "id": 101,
    "title": "深入理解计算机系统（原书第2版）",
    "author": "Randal E. Bryant / David O'Hallaron",
    "publisher": "机械工业出版社",
    "publish_year": 2011,
    "price": "99.00元",
    "rating": 9.7,
    "rating_count": 1196,
    "weighted_score": 9.4821,
    "category": "计算机",
    "tags": ["计算机系统", "底层原理", "经典教材"],
    "summary": "从程序员视角系统讲解计算机系统的核心概念，串联硬件、汇编、操作系统与网络原理。",
    "cover_url": null,
    "in_shelf": true
  },
  "similar_books": [
    {
      "id": 102,
      "title": "操作系统导论",
      "author": "Remzi Arpaci-Dusseau",
      "rating": 9.7,
      "rating_count": 820,
      "weighted_score": 9.3910,
      "category": "计算机",
      "tags": ["操作系统", "底层原理"],
      "summary": "以轻松对话方式深入剖析虚拟化、并发与持久化三大主题。",
      "cover_url": null,
      "in_shelf": false,
      "match_score": 0.6421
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
  "total": 5,
  "items": [
    {
      "book_id": 101,
      "source": "agent",
      "added_at": "2026-12-27 17:30:00",
      "book": { /* BookCard */ }
    }
  ]
}
```

### 11. `POST /api/shelf`
- 请求体：`{ "user_id": 1, "book_id": 101, "source": "manual" }`（`source` 默认 `"manual"`）
- 响应 `200`（重复收藏幂等返回，不报 500）：
```json
{
  "action": "added",
  "user_id": 1,
  "book_id": 101,
  "title": "深入理解计算机系统（原书第2版）"
}
```
> `action` 取值：`"added"` | `"already_exists"`。

### 12. `DELETE /api/shelf/{book_id}`
- Query：`user_id`（int，必填）。
- 响应 `200`：
```json
{ "deleted": true, "user_id": 1, "book_id": 101 }
```

### 13. `GET /api/chat/history`
- Query：`user_id`（int，必填）、`session_id`（可选；不传则返回该用户最近一次活跃会话的记录）。
- 响应 `200`：
```json
{
  "user_id": 1,
  "session_id": "sess-user1-default",
  "messages": [
    {
      "id": 1,
      "role": "user",
      "content": "最近想看点有意思的书",
      "metadata": {},
      "created_at": "2026-12-27 17:20:00"
    },
    {
      "id": 2,
      "role": "assistant",
      "content": "为了更准确地帮你挑书，你现在更想看哪个方向？",
      "metadata": {
        "ask_user": { "question": "你目前更偏向哪种阅读体验？", "options": ["硬核科幻", "悬疑烧脑", "轻松治愈", "历史人文"] },
        "recommended_books": [],
        "shelf_updated": [],
        "tool_trace": [{ "tool": "ask_user", "args": { "question": "你目前更偏向哪种阅读体验？" }, "summary": "需求较模糊，发起 4 选 1 追问" }],
        "used_profile": true
      },
      "created_at": "2026-12-27 17:20:02"
    }
  ]
}
```

### 14. `POST /api/chat`（核心接口）
- **请求体**：
```json
{
  "user_id": 1,
  "session_id": "sess-user1-default",
  "message": "把第二本加到我的书架",
  "use_profile": true,
  "history": [
    { "role": "user", "content": "推荐两本硬科幻" },
    { "role": "assistant", "content": "为你找到两本经典硬科幻：1.《三体》 2.《基地》" }
  ],
  "last_recommended_books": [
    { "index": 1, "id": 204, "title": "三体" },
    { "index": 2, "id": 205, "title": "基地" }
  ]
}
```
> **说明**：`history` 和 `last_recommended_books` 为可选字段；若前端未传，后端自动从 `chat_messages` 表加载最近 12 条消息及最近一次推荐的书籍列表（`recommended_books`），确保多轮对话与“把第二本加到书架”始终稳健。

- **响应体结构（3 种典型场景示例）**：

**场景 A：需求模糊 → 触发 `ask_user` 可点击选项卡片**
```json
{
  "session_id": "sess-user1-default",
  "reply": "想看点有意思的书没问题！我先确认一下你今天的心情和偏爱风格：",
  "ask_user": {
    "question": "你现在更想读哪一类？",
    "options": ["脑洞大开的科幻", "紧张刺激的悬疑", "厚重耐读的历史", "轻松治愈的随笔"]
  },
  "recommended_books": [],
  "shelf_updated": [],
  "tool_trace": [
    { "tool": "ask_user", "args": { "question": "你现在更想读哪一类？", "options": ["脑洞大开的科幻", "紧张刺激的悬疑", "厚重耐读的历史", "轻松治愈的随笔"] }, "summary": "发起偏好追问卡片" }
  ],
  "used_profile": true
}
```

**场景 B：需求明确 → 检索并推荐书籍卡片（注意 `index` 从 1 开始编号）**
```json
{
  "session_id": "sess-user1-default",
  "reply": "结合你的口味，给你精选了这 3 本节奏紧凑又充满想象力的硬科幻：",
  "ask_user": null,
  "recommended_books": [
    {
      "index": 1,
      "id": 204,
      "title": "三体",
      "author": "刘慈欣",
      "publisher": "重庆出版社",
      "publish_year": 2008,
      "rating": 9.4,
      "rating_count": 28000,
      "weighted_score": 9.3910,
      "category": "科幻奇幻",
      "tags": ["硬科幻", "宇宙文明", "黑暗森林"],
      "summary": "地球文明向宇宙发出第一声啼鸣，开启人类与三体文明跨越百年的生死博弈。",
      "cover_url": null,
      "in_shelf": false,
      "match_score": 0.9412,
      "reason": "宏大宇宙观的代表作，兼具科学设定与史诗张力"
    }
  ],
  "shelf_updated": [],
  "tool_trace": [
    { "tool": "search_books", "args": { "query": "宏大 硬科幻", "category": "科幻奇幻", "top_k": 5 }, "summary": "混合检索命中 5 本候选书" },
    { "tool": "get_book_detail", "args": { "book_id": 204 }, "summary": "读取《三体》详情核验匹配度" }
  ],
  "used_profile": true
}
```

**场景 C：指令加书架 → “把第二本加到书架”**
```json
{
  "session_id": "sess-user1-default",
  "reply": "已经帮你把第 2 本《基地》加入书架啦！回到首页刷新后，推荐流也会同步参考这本书。",
  "ask_user": null,
  "recommended_books": [],
  "shelf_updated": [
    { "book_id": 205, "title": "基地", "action": "added" }
  ],
  "tool_trace": [
    { "tool": "add_to_shelf", "args": { "book_id": 205 }, "summary": "已将《基地》加入用户书架 (added)" }
  ],
  "used_profile": true
}
```

---

## 四、前端 Mock 切换指引（D 专用）

D 在 `frontend/src/api/client.js` 中读取 `import.meta.env.VITE_USE_MOCK === 'true'`：
- Mock 模式下直接返回与本文件 **100% 同构** 的 JSON 数据（至少覆盖以上 3 种 `/api/chat` 场景），实现零阻塞开发；
- 联调时将 `.env.local` 中 `VITE_USE_MOCK=false`（或去掉该变量），请求自动经 Vite 代理转发至 `http://localhost:8000/api/...`，业务组件无需改一行代码。
