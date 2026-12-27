# AI Agent 智能图书馆推荐平台 (`library-agent`)

4 人实训小组协作项目：采用 **「离线大数据处理（PySpark） + 在线智能导读与推荐（FastAPI + NumPy + DeepSeek + Vue 3）」** 双层架构。

- **离线层（仅 Role A 运行）**：基于 25.7 万行原始豆瓣书目 `book_excel.csv`，使用 PySpark 完成清洗、窗口去重、贝叶斯加权评分精选 Top 5,000 本书，经 DeepSeek `deepseek-flash` 重新打标补简介、硅基流动 `BAAI/bge-large-zh-v1.5` 批量向量化，并通过 PySpark 聚合统计与 MLlib TF-IDF 预计算 Top-6 相似书。
- **在线层（零 Java/Spark 依赖）**：FastAPI + SQLite3 + NumPy 毫秒级余弦相似度检索 + DeepSeek `deepseek-flash` 原生 Tool Calling 导读 Agent（支持隐私画像开关 `use_profile`、`ask_user` 可点击追问卡片、`add_to_shelf` “把第二本加到书架”）。
- **前端界面**：Vue 3 + Vite + Tailwind CSS，支持轻量演示账号切换、按 12 类目配色的精装书封样式卡片、个性化推荐换一批、PySpark 馆藏分析概览与 AI 导读舱。

---

## 快速开始

### 1. 配置环境变量
```bash
cp .env.example .env
# 在 .env 中填入自己的 DEEPSEEK_API_KEY 与 EMBEDDING_API_KEY（严禁提交 .env）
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

### 3. 离线数据处理（仅 Role A）
```bash
pip install -r requirements-spark.txt
# 需本地安装 Java 11/17 并配置 JAVA_HOME，原始数据集放入 data/raw/book_excel.csv
```

### 4. 前端（Role D）
```bash
cd frontend
npm install
npm run dev
```
访问 `http://localhost:5173`（前端通过 Vite 代理 `/api` 至 `http://localhost:8000`）。

---

## 4 人分工与 Git 分支

| 角色 | 分支 | 独占目录 | 职责 |
| --- | --- | --- | --- |
| **A：数据与 PySpark 算法** | `feat/data-spark` | `data_pipeline/`、`data/`（产出物） | PySpark ETL/MLlib、打标补简介、向量建库、推荐检索模块 |
| **B：AI Agent 与工具核心** | `feat/agent` | `agent/` | DeepSeek Tool Calling 对话引擎、4 工具、隐私开关 |
| **C：后端接口与集成（组长）** | `feat/backend` | `backend/` 及公共契约区 | FastAPI 14 接口、SQLite 持久层、统筹 PR 与联调 |
| **D：前端界面与演示** | `feat/frontend` | `frontend/` | Vue 3 + Tailwind Web 应用、Mock 开发与答辩演示 |

> **协作铁律**：所有成员与 AI Agent 开发前**必须先阅读** [AGENTS.md](AGENTS.md)，严禁直接推送 `main` 或跨目录修改他人代码。

---

## 文档导航

- [AGENTS.md](AGENTS.md) — 全局开发宪法与红线
- [docs/01-data-schema.md](docs/01-data-schema.md) — SQLite 表结构、12 类目枚举、向量与 PySpark 统计产物契约
- [docs/02-api-contract.md](docs/02-api-contract.md) — 14 个 REST API 契约与完整 JSON 示例
- [docs/03-agent-and-algo-interface.md](docs/03-agent-and-algo-interface.md) — `BookSearchEngine`、`run_agent` 函数签名与 Tool Schema
- [docs/04-tasks/role-A-data-spark.md](docs/04-tasks/role-A-data-spark.md) — Role A 任务书
- [docs/04-tasks/role-B-agent.md](docs/04-tasks/role-B-agent.md) — Role B 任务书
- [docs/04-tasks/role-C-backend.md](docs/04-tasks/role-C-backend.md) — Role C 任务书
- [docs/04-tasks/role-D-frontend.md](docs/04-tasks/role-D-frontend.md) — Role D 任务书
- [docs/05-git-collaboration.md](docs/05-git-collaboration.md) — Git 协作规范与 4 天联调里程碑
- [docs/06-agent-kickoff-prompts.md](docs/06-agent-kickoff-prompts.md) — 各角色 AI Agent 第一条启动 Prompt
