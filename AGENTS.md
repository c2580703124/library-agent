# AGENTS.md — AI Agent 智能图书馆推荐平台全局开发宪法

> **重要**：所有参与本项目的成员及其使用的 AI Agent，在编写任何代码前**必须先通读本文件**。本文件是 4 人并行开发的唯一全局规范源，优先级高于任何个人假设。

---

## 一、AI Agent 必读铁律（红线规则）

1. **严格目录隔离**：你只能创建或修改当前角色被授权的独占目录。**严禁**擅自修改其他角色目录或公共契约区（`shared/`、`AGENTS.md`、`docs/`、`requirements.txt`、`.gitignore`、`.env.example`）。如确实需要改接口或表结构，先在群内提出变更请求，由组长（C）统一更新并通知全员。
2. **契约绝对锁定**：数据库表名/字段名、REST API 路径/入参/出参、Python 内部函数签名、12 个主类目枚举值，必须严格遵循 `docs/01~03`。**严禁**自行改名、增删必填字段或发明新返回结构。
3. **严禁硬编码密钥**：任何 API Key（DeepSeek / SiliconFlow）**绝对禁止**写入代码或提交到 GitHub，一律从环境变量（`.env`）读取。
4. **离线与在线彻底解耦**：**PySpark 只允许出现在 `data_pipeline/` 的离线脚本中**。在线服务区（`agent/`、`backend/`、`data_pipeline/recommender.py`）**严禁** `import pyspark`，确保 B、C、D 三位同学零 Java/Spark 依赖即可启动运行。
5. **模型 ID 不可漂移**：
   - 对话 LLM：DeepSeek 官方 API，模型 ID 固定为 `deepseek-flash`（Base URL：`https://api.deepseek.com`）。
   - 向量 Embedding：硅基流动（SiliconFlow），模型 ID 固定为 `BAAI/bge-large-zh-v1.5`（Base URL：`https://api.siliconflow.cn/v1`，1024 维）。建库与在线查询必须完全一致。
6. **最小改动与自测交付**：只做当前任务书要求的功能；禁止引入未约定的重型框架（如 LangChain / CrewAI / FAISS / ChromaDB / JWT / Redis）。每个模块完成后必须在本地跑通自测命令再提交 PR。

---

## 二、系统双层架构总览

本项目采用 **“离线大数据处理（PySpark） + 在线智能导读与推荐（FastAPI + NumPy + DeepSeek）”** 双层架构：

```text
═══════════════════════════【离线层：仅 A 运行】═══════════════════════════
   data/raw/book_excel.csv (257,268 行原始豆瓣书目)
            │
            ▼  PySpark (local[*])：清洗 / 窗口去重 / 贝叶斯加权评分
      精选 Top 5,000 本精品书
            │
            ├──► deepseek-flash 批处理：重新归类(12主类目) + 3~5标签 + 50~80字简介
            ├──► 硅基流动 bge-large-zh-v1.5：生成 1024 维书库向量矩阵
            └──► PySpark 统计聚合 & MLlib (TF-IDF)：馆藏分析 JSON + Top-6 相似书
            │
            ▼  (.toPandas() 落盘，绕开 Windows winutils.exe 报错)
   data/library.db  |  data/book_vectors.npy  |  data/book_id_map.json  |  data/spark_analytics.json

═══════════════════════════【在线层：零 Java/Spark 依赖】═══════════════════════════
   前端 Web (D)：Vue 3 + Vite + Tailwind CSS (端口 5173，代理 /api -> 8000)
            │  REST JSON（普通同步请求，带 loading 状态与 use_profile 隐私开关）
            ▼
   后端 API (C)：FastAPI + Uvicorn (端口 8000) + SQLite3
            ├──► 传统推荐与检索轨 ──► data_pipeline/recommender.py (A)
            │                          • 关键词 + NumPy 向量余弦双路混合检索
            │                          • 书架/历史兴趣向量个性化推荐 & 榜单
            └──► AI 导读 Agent 轨 ──► agent/engine.py (B)
                                       • DeepSeek deepseek-flash (原生 Tool Calling)
                                       • 工具：search_books / get_book_detail / ask_user / add_to_shelf
                                       • 隐私开关 use_profile 控制画像注入
                                       • 支持“把第二本加到书架”精准操作
```

---

## 三、仓库目录归属与写入权限表

```text
library-agent/
├── AGENTS.md                 # [公共契约 - 仅组长 C 维护] 全局开发宪法
├── .env.example              # [公共契约 - 仅组长 C 维护] 环境变量模板
├── .env                      # [本地私有 - 严禁提交 Git] 真实 API Key
├── .gitignore                # [公共契约 - 仅组长 C 维护] Git 忽略规则
├── requirements.txt          # [公共契约 - 仅组长 C 维护] 在线层 Python 依赖
├── docs/                     # [公共契约 - 仅组长 C 维护] 全部开发契约文档
├── shared/                   # [公共契约 - 仅组长 C 维护] 共享常量/Pydantic 模型（建仓时由 C 落地）
├── data/                     # [数据生成物目录]
│   ├── raw/                  #   原始 book_excel.csv（必须 .gitignore）
│   ├── library.db            #   A 生成的 SQLite 数据库（100本样例版 / 5000本正式版）
│   ├── book_vectors.npy      #   A 生成的 float32 L2 归一化向量矩阵 (~20MB)
│   ├── book_id_map.json      #   A 生成的向量行号 -> book_id 映射数组
│   └── spark_analytics.json  #   A 生成的 PySpark 馆藏统计分析 JSON
├── data_pipeline/            # [A 独占目录] PySpark ETL、打标、向量化、MLlib 相似书、推荐引擎
│   ├── make_sample_data.py   #   Day 1 快速生成 100 本联调样例包
│   ├── spark_etl.py          #   PySpark 清洗去重 + 贝叶斯加权选 Top 5,000
│   ├── llm_enrich.py         #   deepseek-flash 批量打标 + 补简介（支持断点续传）
│   ├── build_embeddings.py   #   硅基流动 BAAI/bge-large-zh-v1.5 批量向量化
│   ├── spark_analytics.py    #   PySpark 统计分析 + MLlib TF-IDF 相似书预计算
│   ├── build_sqlite.py       #   汇总写入 data/library.db 并初始化演示用户
│   └── recommender.py        #   【对外模块】在线检索与个性化推荐（禁引 pyspark）
├── agent/                    # [B 独占目录] AI 导读 Agent 核心
│   ├── prompts.py            #   System Prompt 与画像注入模板
│   ├── tools.py              #   4 个 Tool Calling Schema 与分发器
│   └── engine.py             #   【对外模块】run_agent(...) 主循环
├── backend/                  # [C 独占目录] FastAPI 服务与 SQLite CRUD
│   ├── main.py               #   应用入口、CORS、依赖注入、路由挂载
│   ├── db.py                 #   SQLite 连接与表初始化、演示账号种子数据
│   └── routers/
│       ├── users.py          #   轻量账号列表/切换/新建
│       ├── books.py          #   类目/推荐/榜单/PySpark统计/搜索/详情
│       ├── shelf.py          #   书架增删查
│       └── chat.py           #   AI 对话与历史持久化
└── frontend/                 # [D 独占目录] Vue 3 + Vite + Tailwind CSS
```

| 角色 | Git 分支 | 允许修改目录 | 严禁修改目录 |
| --- | --- | --- | --- |
| **A：数据与 Spark 算法** | `feat/data-spark` | `data_pipeline/`、`data/`（产出物） | `agent/`、`backend/`、`frontend/`、公共区 |
| **B：Agent 与工具核心** | `feat/agent` | `agent/` | `data_pipeline/`、`backend/`、`frontend/`、公共区 |
| **C：后端集成（组长）** | `feat/backend` | `backend/` 及公共契约区（须通知全员） | `data_pipeline/`、`agent/`、`frontend/`（除 PR 合并） |
| **D：前端 UI 与演示** | `feat/frontend` | `frontend/` | `data_pipeline/`、`agent/`、`backend/`、公共区 |

---

## 四、锁定的技术栈与环境变量模板

### 技术栈版本基线
- **Python**：3.10+（推荐 3.10 / 3.11，避免 PySpark 与过新 Python 版本兼容问题）
- **离线大数据（仅 A）**：`pyspark>=3.5.0`、`pandas`（需本地安装 Java 11/17 并配置 `JAVA_HOME`）
- **在线后端（B / C）**：`fastapi`、`uvicorn[standard]`、`pydantic>=2.0`、`openai>=1.40.0`、`numpy`、`python-dotenv`、`httpx`
- **数据库**：内置 `sqlite3`（零额外安装）
- **前端（D）**：Node.js 18+、`vue@^3.4`、`vite@^5`、`tailwindcss@^3.4`、`vue-router@^4`、`axios`（或原生 `fetch`）、`lucide-vue-next`（可选图标库）

### `.env.example` 标准模板（全员复制为 `.env` 后填入各自 Key）
```env
# DeepSeek 官方 API（对话 Agent + A 同学离线打标）
DEEPSEEK_API_KEY=your_deepseek_api_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash

# 硅基流动 SiliconFlow（在线 Embedding API，建库与查询必须一致）
EMBEDDING_API_KEY=your_siliconflow_api_key_here
EMBEDDING_BASE_URL=https://api.siliconflow.cn/v1
EMBEDDING_MODEL=BAAI/bge-large-zh-v1.5

# 数据文件路径（相对仓库根目录）
DB_PATH=data/library.db
VECTORS_PATH=data/book_vectors.npy
BOOK_ID_MAP_PATH=data/book_id_map.json
SPARK_ANALYTICS_PATH=data/spark_analytics.json

# 后端服务配置
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

---

## 五、12 个统一主类目枚举（`books.category`）

所有数据入库、前端分类筛选、PySpark 统计分析、精装书封配色，**严格限定**以下 12 个值：

`计算机` | `文学小说` | `科幻奇幻` | `历史传记` | `心理成长` | `哲学宗教` | `经济理财` | `社会科学` | `自然科学` | `商业管理` | `艺术设计` | `生活科普`

---

## 六、开发文档导航

| 文档 | 主要读者 | 核心内容 |
| --- | --- | --- |
| [docs/01-data-schema.md](docs/01-data-schema.md) | A / B / C | SQLite 建表 DDL、向量矩阵规范、`spark_analytics.json`、预置演示账号、100 本样例包标准 |
| [docs/02-api-contract.md](docs/02-api-contract.md) | C / D | 全部 14 个 REST API 的入参/出参/完整 JSON Mock 与 3 种典型聊天响应示例 |
| [docs/03-agent-and-algo-interface.md](docs/03-agent-and-algo-interface.md) | A / B / C | `BookSearchEngine` 与 `run_agent` 函数签名、4 个 Tool Schema、Prompt 规则、混合检索与推荐算法 |
| [docs/04-tasks/role-A-data-spark.md](docs/04-tasks/role-A-data-spark.md) | A + AI | 数据清洗、PySpark ETL/MLlib、LLM 打标、向量化、推荐模块任务书 |
| [docs/04-tasks/role-B-agent.md](docs/04-tasks/role-B-agent.md) | B + AI | Agent 对话引擎、4 工具、隐私开关、“把第二本加到书架”任务书 |
| [docs/04-tasks/role-C-backend.md](docs/04-tasks/role-C-backend.md) | C + AI | 组长初始化、FastAPI 集成、数据库操作、持久化与联调任务书 |
| [docs/04-tasks/role-D-frontend.md](docs/04-tasks/role-D-frontend.md) | D + AI | Vue 3 + Tailwind 界面、Mock 开发、精装书封卡片、AI 导读舱任务书 |
| [docs/05-git-collaboration.md](docs/05-git-collaboration.md) | 全员 | Git 分支规范、`.gitignore`、数据同步、冲突急救、4 天联调里程碑 |
| [docs/06-agent-kickoff-prompts.md](docs/06-agent-kickoff-prompts.md) | 全员 | 直接复制粘贴给 4 位成员各自 AI Agent 的第一条启动 Prompt |
