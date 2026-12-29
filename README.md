# AI Agent 智能图书馆推荐平台 (`library-agent`)

4 人实训小组协作项目：采用 **「离线大数据与协同过滤（PySpark MLlib ALS） + 在线智能导读与融合推荐（FastAPI + NumPy + DeepSeek + Vue 3）」** 双层架构。

- **数据源（`recommend` 主题与作品去重版）**：2,025 本纯图书（已筛选 `item_type = 'book'`）、122,540 条评分（含 `train / test` 切分，1~5 星制）、5,000 位真实用户、6,661 条真实读者短评、2,222 张本地真实封面图（约 50 MB，数据来自 **NeoDB API**）。
- **离线层（仅 Role A 运行）**：PySpark MLlib ALS 协同过滤训练与离线评估（RMSE / MAE）、贝叶斯加权星级、ALS 物品隐向量 Top-6 相似书、演示用户 ALS 离线推荐、硅基流动 `BAAI/bge-large-zh-v1.5` 批量向量化（~8.3 MB），以及 v2.1 旁路增强（隐式 ALS + 共同阅读候选 `recommend_candidates.npz` 与 106 标准主题三级归一化标签 `book_detail_tags.json`）。
- **在线层（零 Java/Spark 依赖）**：FastAPI + SQLite3 + `/covers` 静态封面 + NumPy 毫秒级余弦检索 + `BookSearchEngine` 融合推荐（支持新用户纯 NumPy fold-in + 三级标签偏好）+ DeepSeek `deepseek-flash` 原生 Tool Calling 导读 Agent（支持 `use_profile` 隐私开关、`ask_user` 可点击追问卡片、`add_to_shelf` “把第二本加到书架”、读取真实读者短评）。
- **前端界面**：Vue 3 + Vite + Tailwind CSS，读者视角左侧栏改版（`AppSidebar.vue`、26 类目弹出筛选 `CategoryPicker.vue`、Top 3 领奖台榜单、网格/层板双视图书架、直铺式 AI 导读），并附低调答辩演示入口（`/analytics` PySpark/ALS 评估看板 + 对话内可折叠「查看思考过程」`ToolTrace.vue`），真实图书封面（缺图优雅降级为精装书封样式）。

---

## 快速开始

### 1. 准备数据集与环境变量
1. 将组内分发的 `recommend` 数据集解压放到 `data/recommend/` 下（确保存在 `data/recommend/works.csv`、`ratings.csv`、`users.csv`、`reviews.csv` 与 `covers/`）。
2. 复制环境变量模板并填入自己的 Key：
   ```bash
   cp .env.example .env
   ```

### 2. 在线后端（Role B / C）
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```
打开 `http://localhost:8000/docs` 查看 Swagger 接口文档。

### 3. 离线 PySpark ALS 与向量建库（仅 Role A）
```bash
pip install -r requirements-spark.txt
# 需本地安装 Java 11/17 并配置 JAVA_HOME
# 依次运行：
#   python data_pipeline/spark_als_pipeline.py
#   python data_pipeline/build_embeddings.py
#   python data_pipeline/build_sqlite.py
```

### 4. 前端（Role D）
```bash
cd frontend
npm install
cp .env.example .env   # 联调真实后端时请将 VITE_USE_MOCK 改为 false（未设置时默认为 true）并重启 npm run dev
npm run dev
```
访问 `http://localhost:5173`（Vite 自动将 `/api` 和 `/covers` 代理至 `http://localhost:8000`）。

---

## 4 人分工与 Git 分支

| 角色 | 分支 | 独占目录 | 职责 |
| --- | --- | --- | --- |
| **A：数据与 Spark ALS 算法** | `feat/data-spark` | `data_pipeline/`、`data/`（产出物） | PySpark ALS 协同过滤与评估、向量建库、入库与在线三路融合推荐 |
| **B：AI Agent 与工具核心** | `feat/agent` | `agent/` | DeepSeek Tool Calling 对话引擎、4 工具（含短评核验）、隐私开关 |
| **C：后端接口与集成（组长）** | `feat/backend` | `backend/` 及公共契约区 | FastAPI 14 接口、`/covers` 静态挂载、SQLite 8 表、统筹 PR 与联调 |
| **D：前端界面与演示** | `feat/frontend` | `frontend/` | Vue 3 + Tailwind Web 应用、真实封面、Mock 开发与答辩演示 |

> **协作铁律**：所有成员与 AI Agent 开发前**必须先阅读** [AGENTS.md](AGENTS.md)，严禁直接推送 `main` 或跨目录修改他人代码。

---

## 文档导航

- [AGENTS.md](AGENTS.md) — 全局开发宪法与红线（v2.1，兼容 v2.0 契约）
- [docs/01-data-schema.md](docs/01-data-schema.md) — 8 张 SQLite 表结构、26 类目、3 个真实演示用户、ALS 与向量产物契约
- [docs/02-api-contract.md](docs/02-api-contract.md) — 14 个 REST API 契约、`/covers` 静态资源与 3 种聊天响应示例
- [docs/03-agent-and-algo-interface.md](docs/03-agent-and-algo-interface.md) — `BookSearchEngine`、`run_agent` 函数签名与 Tool Schema
- [docs/04-tasks/role-A-data-spark.md](docs/04-tasks/role-A-data-spark.md) — Role A 任务书
- [docs/04-tasks/role-B-agent.md](docs/04-tasks/role-B-agent.md) — Role B 任务书
- [docs/04-tasks/role-C-backend.md](docs/04-tasks/role-C-backend.md) — Role C 任务书
- [docs/04-tasks/role-D-frontend.md](docs/04-tasks/role-D-frontend.md) — Role D 任务书
- [docs/05-git-collaboration.md](docs/05-git-collaboration.md) — Git 协作规范与 4 天联调里程碑
- [docs/06-agent-kickoff-prompts.md](docs/06-agent-kickoff-prompts.md) — 各角色 AI Agent 第一条启动 Prompt

---

## 数据来源致谢

本项目图书书目、简介与封面元数据来源于 **[NeoDB API](https://neodb.social/developer/)**，仅用于课程实训与本地原型演示。使用前请参阅 [NeoDB 开发者须知](https://neodb.social/pages/terms/)。
