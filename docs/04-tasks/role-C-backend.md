# Role C 任务书（v2.0）：后端接口与系统集成（兼组长）

- **负责分支**：`feat/backend`（公共契约区由你统一维护）
- **允许修改目录**：`backend/`，以及公共区 `AGENTS.md` / `README.md` / `docs/` / `shared/` / `requirements*.txt` / `.gitignore` / `.env.example`（变更须通知全员）
- **严禁修改目录**：`data_pipeline/`、`agent/`、`frontend/`（仅通过 PR 审阅合并）
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[01-data-schema.md](../01-data-schema.md)、[02-api-contract.md](../02-api-contract.md)、[03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md)

---

## 一、你的双重核心使命

1. **作为组长**：维护仓库契约与 `main` 分支稳定、向组员分发 `data/recommend/`（含 `covers/`）数据集、审阅 PR、统筹 Day 1–4 联调。
2. **作为后端开发**：用 FastAPI + SQLite3 实现 [02-api-contract.md](../02-api-contract.md) 定义的全部 **14 个 REST API** 并**静态挂载 `/covers` 本地封面目录**，串接 **A 的 `BookSearchEngine`** 和 **B 的 `run_agent`**。

---

## 二、分步实施计划

### Step 1：数据库层 `backend/db.py`
- 使用内置 `sqlite3`，启用 `row_factory = sqlite3.Row` 与 `PRAGMA foreign_keys = ON;`。
- `init_db(db_path)`：
  - 幂等执行 [01-data-schema.md](../01-data-schema.md#三sqlite-数据库建表-ddldatalibrarydb共-8-张表) 中全部 **8 张表**（`books`, `book_reviews`, `book_similarities`, `als_recommendations`, `users`, `user_shelf`, `search_history`, `chat_messages`）的 `CREATE TABLE IF NOT EXISTS` 与索引；
  - 幂等播种 3 个真实历史映射演示用户（复用 `shared.constants.DEMO_USERS`：`#865 编程与投资读者`、`#1436 推理悬疑迷`、`#1262 中国文学读者`）。
- 提供辅助转换函数 `format_cover_url(cover_path: str) -> str | None`：
  - 例：`"covers/981.webp"` → `"/covers/981.webp"`（严禁按 `work_id` 拼接路径！）。
- 封装干净的 CRUD 辅助函数：
  - 用户列表 / get-or-create 用户（新用户 `dataset_user_id=None`）
  - 查书详情 + 高赞短评 Top-5（`book_reviews ORDER BY vote_count DESC LIMIT 5`）+ ALS 相似书 Top-6（`book_similarities ORDER BY similarity DESC LIMIT 6`）
  - 批量查 `in_shelf` 状态
  - 书架增（幂等返回 `added` / `already_exists`）、删、查（含 `source`: `seed / manual / agent`）
  - 搜索历史记录与近期 N 条查询
  - 构建用户画像 `build_user_profile(user_id)`（返回 `dataset_user_id`, `username`, `shelf_book_ids`, `shelf_titles`, `top_categories`, `recent_queries`）
  - 对话历史读写（`chat_messages`）

### Step 2：FastAPI 应用与路由 `backend/main.py` + `backend/routers/`
- `backend/main.py`：
  - `lifespan` 启动时调用 `load_dotenv()`、`init_db()`，初始化全局单例 `BookSearchEngine`；
  - 配置 CORS 中间件（允许 `CORS_ORIGINS`）；
  - **挂载本地真实封面静态目录**：若 `COVERS_DIR` 目录存在，挂载 `app.mount("/covers", StaticFiles(directory=covers_dir), name="covers")`；不存在时打印醒目警告，不阻断服务启动；
  - 挂载 4 组路由及 `GET /api/health`（包含 `book_count`, `vectors_loaded`, `vector_count`, `als_available`, `llm_model`, `embedding_model`）。
- `backend/routers/users.py`：`GET /api/users`、`POST /api/users`。
- `backend/routers/books.py`：
  - **路由注册顺序铁律**：`categories` → `recommendations` → `rankings` → `analytics` → `search` → `{book_id}`；
  - `GET /api/books/categories` 按书量降序返回全部 26 个类目；
  - `GET /api/books/recommendations` 调用 `search_engine.recommend_for_user(user_id, dataset_user_id, shelf_book_ids, recent_queries, limit, exclude_ids)`；
  - `GET /api/books/search` 同时有非空 `q` 和 `user_id` 时写入 `search_history`，`min_rating` 范围校验 `0.0 ~ 5.0`；
  - `GET /api/books/analytics` 原样返回 `data/spark_analytics.json`（缺失返回 `404` 提示先运行 A 的离线脚本）；
  - `GET /api/books/{book_id}` 返回 `{"book": ..., "reviews": [...], "similar_books": [...]}`。
- `backend/routers/shelf.py`：`GET /api/shelf`、`POST /api/shelf`、`DELETE /api/shelf/{book_id}`。
- `backend/routers/chat.py`：
  - `GET /api/chat/history`；
  - `POST /api/chat`：
    1. 若 `use_profile=True` 查 `build_user_profile(user_id)`，否则 `None`；
    2. `history` 为空时从 `chat_messages` 自动读取最近 12 条；
    3. `last_recommended_books` 为空时从该会话最近一条含 `recommended_books` 的 assistant 消息自动提取 `[{index, id, title}]`；
    4. 构造 `db_callbacks = {"get_book_detail": ..., "add_to_shelf": ...}`（`get_book_detail` 内含 Top-5 高赞短评供 Agent 核验口碑，`add_to_shelf` 强制传 `source="agent"`）；
    5. 调 `run_agent(...)`，补充 `in_shelf` 最新状态，持久化本轮 user/assistant 消息并返回 JSON。

### Step 3：模块未合入时的平滑开发
- 对 `BookSearchEngine` 与 `run_agent` 使用轻量 `try/except ImportError` fallback 桩，保证 A/B PR 合并前 FastAPI 就能正常启动供 D 联调。

---

## 三、自测与验收清单

- [ ] `uvicorn backend.main:app --reload --port 8000` 零报错，`http://localhost:8000/docs` 显示全部 14 个接口且路由无遮蔽。
- [ ] 访问 `http://localhost:8000/covers/1.jpg` 与 `http://localhost:8000/covers/981.webp` 均直接返回 `200` 图片响应。
- [ ] `GET /api/health` 正确显示 `book_count: 2025`、`vectors_loaded: true`、`als_available: true`。
- [ ] `GET /api/books/1` 同时返回完整 `book`、`reviews`（真实短评）与 `similar_books`（ALS Top-6 相似书）。
- [ ] `GET /api/books/recommendations?user_id=1` 返回 `strategy: "als_vector_hybrid"` 且传 `exclude_ids` 能实现“换一批”。
- [ ] 完整走通 `POST /api/chat` 推荐 → “把第二本加到书架” → `GET /api/shelf` 验证 `source='agent'` 入库。
- [ ] 确认在线后端零 `pyspark` 依赖、无 `.env` / `data/recommend/` 误提交进 Git。
