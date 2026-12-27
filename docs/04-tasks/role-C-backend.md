# Role C 任务书：后端接口与系统集成（兼组长）

- **负责分支**：`feat/backend`（公共契约区由你统一维护）
- **允许修改目录**：`backend/`，以及公共区 `AGENTS.md` / `docs/` / `shared/` / `requirements.txt` / `.gitignore` / `.env.example`（变更须通知全员）
- **严禁修改目录**：`data_pipeline/`、`agent/`、`frontend/`（仅通过 PR 审阅合并）
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[01-data-schema.md](../01-data-schema.md)、[02-api-contract.md](../02-api-contract.md)、[03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md)

---

## 一、你的双重核心使命

1. **作为组长**：在 Day 1 初始化 Git 仓库骨架（`.gitignore`、`.env.example`、`requirements.txt`、`shared/` 常量与 Pydantic 模型），托管文档、审阅 PR、把控契约不变形，并统筹 Day 1–4 联调。
2. **作为后端开发**：用 FastAPI + SQLite3 实现 [02-api-contract.md](../02-api-contract.md) 定义的全部 **14 个 REST API**，把 **A 的 `BookSearchEngine`** 和 **B 的 `run_agent`** 无缝串接在一起，完成对话与书架的持久化闭环。

---

## 二、分步实施计划

### Step 1（Day 1 上午）：仓库初始化与公共骨架
- 创建 GitHub / Gitee 私有或公开仓库，提交：
  - `AGENTS.md` 与 `docs/`（本套开发文档）
  - `.gitignore`（完整模板见 [05-git-collaboration.md](../05-git-collaboration.md)）
  - `.env.example`（严格按 [AGENTS.md](../../AGENTS.md)）
  - `requirements.txt`（在线层依赖：`fastapi`, `uvicorn[standard]`, `pydantic>=2.0`, `openai>=1.40.0`, `numpy`, `python-dotenv`, `httpx`；**不要把 `pyspark` 放进主 `requirements.txt`**，可另注说明仅 A 按需安装）
  - 空目录占位：`data_pipeline/`、`agent/`、`backend/`、`frontend/`、`shared/`、`data/raw/`（用 `.gitkeep`）
- 通知全员拉取仓库、各自切出功能分支、复制 `.env.example` 为 `.env`。

### Step 2：数据库层 `backend/db.py`
- 使用内置 `sqlite3`，每次请求使用连接上下文管理器并启用：
  - `conn.row_factory = sqlite3.Row`
  - `PRAGMA foreign_keys = ON;`
- 提供 `init_db(db_path)`：
  - 幂等执行 [01-data-schema.md](../01-data-schema.md#三sqlite-数据库建表-ddldatalibrarydb) 中全部 6 张表的 `CREATE TABLE IF NOT EXISTS` 及索引；
  - 幂等播种 3 个演示用户（`id=1 科幻硬核控`、`id=2 计算机学习者`、`id=3 人文历史读者`），若其 `user_shelf` 为空且 `books` 表有数据，按对应类目各补 5 本收藏并插入 2 条初始 `search_history`。
- 封装干净的 CRUD 辅助函数：
  - 用户列表 / get-or-create 用户
  - 查书详情（自动解析 `tags` JSON 字符串为 `list[str]`）/ 查相似书 / 批量查 `in_shelf` 状态
  - 书架增（幂等返回 `added` / `already_exists`）、删、查
  - 搜索历史记录与近期 N 条查询
  - 用户画像构建 `build_user_profile(user_id)`（返回 `username`、`shelf_titles`、`top_tags`、`recent_queries`、`shelf_book_ids`）
  - 对话历史读写（`chat_messages` 存 `metadata_json`，读取时反序列化为 `metadata`）

### Step 3：FastAPI 应用与路由 `backend/main.py` + `backend/routers/`
严格实现 [02-api-contract.md](../02-api-contract.md) 中全部 14 个接口：
- `backend/main.py`：
  - 启动时（`lifespan`）调用 `load_dotenv()`、`init_db()`，初始化全局单例 `BookSearchEngine`（若 `data/library.db` 暂未就绪，记录清晰警告而不是崩溃）；
  - 配置 CORS 中间件，允许 `CORS_ORIGINS`（默认 `http://localhost:5173,http://127.0.0.1:5173`）；
  - 挂载 4 组路由及 `GET /api/health`。
- `backend/routers/users.py`：`GET /api/users`、`POST /api/users`。
- `backend/routers/books.py`：
  - **路由注册顺序铁律**：`categories` → `recommendations` → `rankings` → `analytics` → `search` → `{book_id}`！
  - 所有返回 `BookCard` 的接口若传入了 `user_id`，统一批量填充 `in_shelf: bool`；
  - `GET /api/books/search` 若同时传入非空 `q` 和 `user_id`，自动写入 `search_history`；
  - `GET /api/books/analytics` 直接读取并原样返回 `SPARK_ANALYTICS_PATH` 指定的 JSON 文件（缺失时返回 `404` 并提示等待 A 生成）。
- `backend/routers/shelf.py`：`GET /api/shelf`、`POST /api/shelf`、`DELETE /api/shelf/{book_id}`。
- `backend/routers/chat.py`：
  - `GET /api/chat/history`：若未传 `session_id`，返回该用户最近一次会话；无历史则返回空数组与默认 `session_id`（如 `f"sess-user{user_id}-default"`）。
  - `POST /api/chat`：
    1. 校验用户存在；
    2. 若 `req.use_profile=True`，调用 `build_user_profile(user_id)`；否则 `user_profile=None`；
    3. 若 `req.history` 为空，自动从 `chat_messages` 读取最近 12 条消息；
    4. 若 `req.last_recommended_books` 为空，自动从该会话最近一条含非空 `recommended_books` 的 assistant 消息 `metadata_json` 中提取 `[{index, id, title}]`；
    5. 构造 `db_callbacks = {"get_book_detail": ..., "add_to_shelf": ...}`（注意把 `source="agent"` 传入）；
    6. 调用 B 的 `run_agent(...)`；
    7. 若 `result["recommended_books"]` 非空，为每本书补充当前用户的最新 `in_shelf` 状态；
    8. 将本轮 `user` 消息与 `assistant` 消息（连同完整 `metadata_json`）写入 `chat_messages`；
    9. 返回完整响应 JSON。

### Step 4：模块未就绪时的平滑开发（Day 1）
在 A 的 `recommender.py` 或 B 的 `agent/engine.py` 尚未合并进 `main` 之前，C 可在 `backend/` 内写极轻量的临时 fallback 导入（`try: from agent.engine import run_agent except ImportError:` 返回桩数据），确保 FastAPI 服务和 `/docs` 第一天就能跑起来并供 D 联调。

---

## 三、自测与验收清单

- [ ] 启动命令 `uvicorn backend.main:app --reload --port 8000` 零报错，打开 `http://localhost:8000/docs` 可见全部 14 个接口且无重复/遮蔽路由。
- [ ] `GET /api/health` 正确返回书库数量、`vectors_loaded` 状态及 `deepseek-flash` / `BAAI/bge-large-zh-v1.5`。
- [ ] `POST /api/users` 连续两次传相同昵称能幂等返回同一用户（`created` 先 `true` 后 `false`）。
- [ ] `GET /api/books/recommendations?user_id=1&exclude_ids=...` 能正常过滤已推荐书并实现“换一批”。
- [ ] 完整跑通“前端/Swagger 调 `POST /api/chat` 推荐书 → 再说‘把第二本加到书架’ → 查 `GET /api/shelf` 确认 `source='agent'` 入库 → 刷新 `GET /api/books/recommendations` 确认书架影响推荐变化”。
- [ ] 确认 `GET /api/books/analytics` 返回真实 PySpark 聚合 JSON，且整个后端进程零 `pyspark` 依赖。
- [ ] PR 合并前已核对：没有组员误提交 `.env`、`data/raw/` 大文件或跨目录篡改代码。
