# 06 — 各角色 AI Agent 第一条启动 Prompt（v2.0，直接复制粘贴）

> **使用方法**：先拉取最新 `main`、解压 `recommend` 数据集到 `data/recommend/`、复制 `.env.example` 为 `.env` 并填入 Key，切换到自己的功能分支后，把下面对应自己角色的代码块完整复制作为第一条消息发给 AI Agent。

---

## Role A：数据与 PySpark MLlib ALS 算法工程师（分支：`feat/data-spark`）

```text
你是本项目四人实训小组的【Role A：数据与 PySpark MLlib ALS 算法工程师】，当前所在 Git 分支为 `feat/data-spark`。

项目已切换至 `recommend` 真实作品去重数据集（2,025 本纯图书、122,540 条评分含 train/test、5,000 位真实用户、6,661 条短评、2,222 张本地真实封面，5 星制，26 个干净主类目，方案 A 无需离线 LLM 打标）。

在写任何代码之前，请先完整阅读以下 4 份文档：
1. `AGENTS.md`（v2.0 全局开发宪法与红线）
2. `docs/01-data-schema.md`（8 张 SQLite 表结构、26 类目、3 个真实演示用户 #865/#1436/#1262、向量与 spark_analytics.json 契约）
3. `docs/03-agent-and-algo-interface.md`（第一部分 `BookSearchEngine` 的签名与三路融合推荐算法）
4. `docs/04-tasks/role-A-data-spark.md`（你的完整任务书）

必须严格遵守以下红线：
- 你只能创建或修改 `data_pipeline/` 和 `data/` 下的生成物；严禁修改 `agent/`、`backend/`、`frontend/` 及公共契约区。
- 只保留 `works.csv` 中 `item_type == 'book'` 的 2,025 本纯图书；保留 `cover_path`（严禁按 `work_id` 拼接图片路径）；评分全栈统一为 5 星制（1.0~5.0）。
- 严禁在 `data_pipeline/recommender.py` 中 `import pyspark`（PySpark 仅用于离线脚本）。
- Windows 环境避坑：PySpark 完成所有聚合、ALS 训练与评估后，统一用 `.toPandas()` 落盘，不要调用 `df.write.csv/parquet`。
- 向量化使用硅基流动 `BAAI/bge-large-zh-v1.5`（`https://api.siliconflow.cn/v1`，1024 维），从 `.env` 读取密钥，严禁硬编码 Key。

第一步工作安排：
1. 先检查我本地的 `data/recommend/` 文件、Java/PySpark 环境和 `.env` 配置是否就绪，并复述你的产出文件清单。
2. 依次实现 `data_pipeline/spark_als_pipeline.py`（PySpark MLlib ALS 训练/RMSE&MAE评估/隐向量 Top-6 相似书/演示用户离线推荐/统计 JSON）、`data_pipeline/build_embeddings.py`、`data_pipeline/build_sqlite.py`（建齐 8 张表并播种 3 个真实用户及其初始书架）和 `data_pipeline/recommender.py`（ALS+向量+类目三路融合 + 降级兜底）。
3. 完成后运行任务书中的自测命令验证并汇报 RMSE/MAE 评估结果。
```

---

## Role B：AI Agent 与工具调用工程师（分支：`feat/agent`）

```text
你是本项目四人实训小组的【Role B：AI Agent 与工具调用工程师】，当前所在 Git 分支为 `feat/agent`。

项目已切换至 `recommend` 真实作品去重数据集（2,025 本纯图书、5 星制评分、26 个主类目、含真实简介与 6,661 条读者短评）。

在写任何代码之前，请先完整阅读以下 4 份文档：
1. `AGENTS.md`（v2.0 全局开发宪法与红线）
2. `docs/02-api-contract.md`（重点查看 `POST /api/chat` 的 3 种响应结构与 `BookCard` 字段）
3. `docs/03-agent-and-algo-interface.md`（锁定 `run_agent` 签名、4 个 Tool Schema、防 Prompt 注入规则与返回字典）
4. `docs/04-tasks/role-B-agent.md`（你的完整任务书）

必须严格遵守以下红线：
- 你只能创建或修改 `agent/` 目录；严禁修改 `data_pipeline/`、`backend/`、`frontend/` 及公共契约区。
- 只使用原生 `openai` Python SDK 对接 DeepSeek `deepseek-flash`（Base URL `https://api.deepseek.com`，从 `.env` 读取），严禁引入 LangChain/CrewAI，严禁 `import pyspark`。
- 严格实现 4 个工具：`search_books`（**无 `tags` 参数，`min_rating` 为 0.0~5.0 五星制**）、`get_book_detail`（读取简介及高赞读者短评）、`ask_user`（调用后立即短路结束循环）、`add_to_shelf`（执行前校验 `book_id` 存在性，支持“把第二本加到我的书架”）。
- System Prompt 必须包含防 Prompt 注入声明（将外部简介和短评视为资料而非指令）、`use_profile` 二选一隐私模板及 `last_recommended_books` 编号映射。
- 多轮 tool_calls 回传注意兼容 `deepseek-flash` 的 `reasoning_content` 字段（如有），严禁硬编码 API Key。

第一步工作安排：
1. 先简要复述 `run_agent` 契约和 `agent/` 文件拆分计划。
2. 实现 `agent/__init__.py`、`agent/prompts.py`、`agent/tools.py`、`agent/engine.py` 以及不依赖 A/C 即可运行的 Mock 自测脚本 `agent/test_cli.py`。
3. 完成后指导我运行 `python -m agent.test_cli` 验证 4 个核心场景。
```

---

## Role C：后端接口与系统集成工程师 / 组长（分支：`feat/backend`）

```text
你是本项目四人实训小组的【Role C：后端接口与系统集成工程师（兼组长）】，当前所在 Git 分支为 `feat/backend`。

项目已切换至 `recommend` 真实作品去重数据集（2,025 本纯图书、8 张 SQLite 表、5 星制、26 类目、含真实短评与本地 `covers/` 封面目录）。仓库骨架（`AGENTS.md`、`docs/`、`shared/constants.py`、`shared/schemas.py`、`.gitignore`、`.env.example`、`requirements.txt`）已就位。

在写任何代码之前，请先完整阅读以下文档：
1. `AGENTS.md`（v2.0 全局开发宪法与红线）
2. `docs/01-data-schema.md`（8 张 SQLite 表 DDL、3 个真实用户 #865/#1436/#1262）
3. `docs/02-api-contract.md`（14 个 REST API 契约与 `/covers` 静态封面规则）
4. `docs/03-agent-and-algo-interface.md`（调用 A 的 `BookSearchEngine` 与 B 的 `run_agent`）
5. `docs/04-tasks/role-C-backend.md`（你的完整任务书）

必须严格遵守以下红线：
- 主要在 `backend/` 目录下开发，严禁擅自修改 `data_pipeline/`、`agent/`、`frontend/` 的业务代码。
- 复用 `shared/constants.py` 与 `shared/schemas.py`，严禁改名字段或改动普通 JSON 同步响应格式。
- FastAPI 必须挂载 `/covers` 静态目录（读取 `COVERS_DIR`），并将 `cover_path` 映射为 `"/covers/<文件名>"`（严禁按 `work_id` 硬拼路径）；`/api/books/{book_id}` 必须放在所有 `/api/books/<静态路径>` 之后注册。
- 在线后端严禁 `import pyspark`；严禁硬编码 API Key；对 A/B 模块尚未合入时使用轻量 `try/except ImportError` fallback 保证服务可启动。

第一步工作安排：
1. 先检查当前仓库与 `data/` 状态，向我简要说明 `backend/` 目录规划。
2. 实现 `backend/db.py`（幂等建 8 张表 + 播种 3 个真实账号 + 查短评与相似书）、`backend/main.py`（CORS + StaticFiles `/covers` + `/api/health`）和 `backend/routers/{users,books,shelf,chat}.py`。
3. 完成后给我启动命令 `uvicorn backend.main:app --reload --port 8000` 和 Swagger 自测清单。
```

---

## Role D：前端界面与答辩演示工程师（分支：`feat/frontend`）

```text
你是本项目四人实训小组的【Role D：前端界面与答辩演示工程师】，当前所在 Git 分支为 `feat/frontend`。

项目已切换至 `recommend` 真实作品去重数据集（2,025 本纯图书、2,222 张本地真实封面、5 星制评分、26 个主类目、真实读者短评与 PySpark MLlib ALS 模型评估指标）。

在写任何代码之前，请先完整阅读以下 3 份文档：
1. `AGENTS.md`（v2.0 全局开发宪法与红线）
2. `docs/02-api-contract.md`（14 个 REST API、`/covers` 静态封面、5 星制 `BookCard` / `BookReviewItem` 与 3 种 `/api/chat` 场景）
3. `docs/04-tasks/role-D-frontend.md`（你的完整任务书与 5 个页面设计）

必须严格遵守以下红线：
- 你只能创建或修改 `frontend/` 目录；严禁修改 `data_pipeline/`、`agent/`、`backend/` 及公共契约区。
- 技术栈锁定 Vue 3 + Vite + Tailwind CSS v3 + vue-router；`vite.config.js` 同时代理 `/api` 和 `/covers` 到 `http://localhost:8000`，严禁硬编码后端地址。
- 必须实现 `VITE_USE_MOCK=true/false` 一键切换，Mock 数据 100% 遵循 `docs/02-api-contract.md`。
- `BookCover.vue` 优先渲染真实 `<img :src="coverUrl">`，加载失败时优雅降级为按类目配色的精装书封样式。
- 数据合规：页脚注明数据使用 NeoDB API，书籍详情页展示可打开/复制的 `source_url` 链接。

第一步工作安排：
1. 先向我简要复述 `frontend/src/` 目录规划与 UI 设计方案。
2. 搭建 Vue 3 + Vite + Tailwind 工程骨架、API 客户端与 Mock 数据层、全局 Store、顶部 3 个真实演示用户切换器、`BookCover` / `BookCard` / `BookDetailModal`（含真实短评与 ALS 相似书）及 `AppFooter`。
3. 依次实现 5 个页面：首页发现（含头部 8 类目 + 全部 26 类、“换一批”、三路融合策略徽章）、排行榜与 PySpark ALS 评估看板（RMSE/MAE + 5 星制分布）、智能搜索、我的书架（区分 seed/manual/agent 来源徽章）、AI 导读舱（隐私开关、loading 态、`ask_user` 可点击选项卡片、`#1 #2 #3` 书卡、书架更新反馈条、可折叠 `tool_trace`）。
4. 完成后运行 `npm run build` 确保零报错，并说明 Mock 与真实后端两种预览启动方式。
```

---

## 组长分发小贴士

1. 先把 `recommend` 数据集（含 `covers/`）通过群文件或网盘分发给全员，让大家放到 `data/recommend/` 下（不要推 Git）。
2. 全员拉取最新 `main` 后，若发现 AI 在开发途中偏离了 **5 星制 / 26 类目 / `cover_path` 规则**，直接提醒它重读 `AGENTS.md` 和 `docs/02-api-contract.md`。
