# 05 — Git 协作规范与 4 天联调里程碑

4 个人各自用 AI Agent 写代码时，**代码冲突 90% 来自越界修改和忘记同步主分支**。本手册采用最简单稳健的 **“受保护 `main` + 个人功能分支 + PR 合并”** 模式。

---

## 一、仓库初始化与 `.gitignore` 必配清单（组长 C 执行）

在 GitHub（或国内访问更快的 Gitee）新建仓库 `library-agent`，**第一次提交必须包含以下 `.gitignore`**：

```gitignore
# === 绝对禁止上传的密钥 ===
.env
.env.local
.env.*.local

# === 原始大数据集与中间缓存（防止仓库爆炸） ===
data/raw/
data/intermediate/
*.zip
*.tar.gz

# === Python 缓存与虚拟环境 ===
__pycache__/
*.py[cod]
.venv/
venv/
.pytest_cache/
*.egg-info/

# === PySpark / Java 本地临时文件 ===
metastore_db/
derby.log
spark-warehouse/

# === 前端依赖与构建产物 ===
frontend/node_modules/
frontend/dist/

# === IDE 与系统杂项 ===
.vscode/
.idea/
.DS_Store
Thumbs.db
```

### 关于生成物 `data/` 的同步策略
- `data/raw/book_excel.csv`（约 40MB+ / 25.7 万行）和 `data/intermediate/` **绝不进 Git**，A 同学本地放置即可。
- 正式交付的 4 个数据产物：
  - `data/library.db`（5,000 本约 3~5 MB）
  - `data/book_vectors.npy`（5,000 × 1024 float32，约 20 MB）
  - `data/book_id_map.json`（约 30 KB）
  - `data/spark_analytics.json`（约 5 KB）
  - **推荐做法**：体积都在 GitHub 单文件 100MB 限制以内（也可以放群文件/网盘）。建议 **100 本样例包直接随 Git 提交**（< 1 MB，全员 `git pull` 即用）；5,000 本正式版若网络较慢，可走群文件/网盘分发，并同时在 `data/.gitignore` 或主分支更新一次版本。

---

## 二、分支策略与命名约定

- `main`：**稳定主分支**，随时可启动演示，**禁止任何人直接 `git push origin main`**。
- 4 条个人功能分支（Day 1 基于 `main` 创建）：

| 成员 | 分支名 | 独占写入目录 |
| --- | --- | --- |
| A（数据与 PySpark） | `feat/data-spark` | `data_pipeline/`、`data/`（产出物） |
| B（AI Agent） | `feat/agent` | `agent/` |
| C（后端 + 组长） | `feat/backend` | `backend/` 及公共契约区 |
| D（前端） | `feat/frontend` | `frontend/` |

---

## 三、每日开发与 PR 合并标准 5 步流

```bash
# 1. 开工前：先拉取最新 main 并同步到自己分支（避免后期大冲突）
git checkout main
git pull origin main
git checkout feat/<你的分支名>
git merge main

# 2. 在自己的独占目录里用 AI Agent 开发并本地自测

# 3. 检查改了哪些文件（红线自查：绝对不能出现 .env 或别人的目录！）
git status

# 4. 提交并推送到自己的远程分支（Commit 格式：feat/fix/docs/chore(模块): 简述）
git add <你的目录>
git commit -m "feat(agent): 实现 ask_user 选项卡片与 add_to_shelf 映射"
git push origin feat/<你的分支名>

# 5. 在 GitHub / Gitee 上发起 Pull Request (PR) -> 目标分支 main
#    提醒组长 C 审阅并点击 Merge；合并后全员重复第 1 步拉取最新代码。
```

### 组长 C 审阅 PR 快速检查表（1 分钟/个）
- [ ] PR 的 `Files changed` 里是否**只包含该成员允许修改的目录**？
- [ ] 有没有误提交 `.env`、`node_modules/`、`__pycache__/`、`data/raw/`？
- [ ] 是否私自修改了 API 字段、SQLite 表字段或函数签名？
- [ ] 本地拉下合并后能否跑通对应自测命令？

---

## 四、公共契约变更流程

如果开发途中确实发现某个字段名或接口需要调整：
1. **禁止**个人直接在自己分支里改 `docs/`、`shared/` 或硬改接口；
2. 在群里发简短说明：`【契约变更】接口/表名 + 改动内容 + 影响角色`；
3. 组长 C 确认无误后，统一修改 `docs/01~03`（及 `shared/`）提交到 `main`；
4. 全员立即 `git pull origin main` 并 `git merge main`，然后让各自的 AI Agent 重新读取更新后的契约文档继续开发。

---

## 五、常见事故急救命令

### 1. 误把 `.env`（API Key）提交到了 Git
```bash
# 立即从 Git 追踪中移除（保留本地文件）
git rm --cached .env
git commit -m "chore: remove .env from tracking"
git push origin feat/<你的分支名>
```
> **重要安全提醒**：只要 `.env` 曾经 push 到过远程仓库，**必须立刻去 DeepSeek / 硅基流动后台作废并重新生成 API Key**！

### 2. AI Agent 不小心改乱了别人的目录
```bash
# 还原指定目录下所有未提交改动
git checkout -- <别人目录名>/

# 或者直接恢复该目录到与 main 一致
git checkout main -- <别人目录名>/
```

### 3. 本地合并 `main` 时出现冲突
- **先看冲突文件**：如果是你独占目录外的文件，直接采用 `main` 版本：
  ```bash
  git checkout --theirs <文件路径>
  git add <文件路径>
  ```
- 如果确实有疑问，保留现场截图发给组长 C 协调，**不要盲目 `git push --force`**。

---

## 六、4 天敏捷开发与每日联调检查表

| 天数 | A（数据 & Spark） | B（Agent） | C（后端 & 组长） | D（前端） | 当日验收里程碑 |
| --- | --- | --- | --- | --- | --- |
| **Day 1** | 建 **100 本样例包**（db + npy + json）推给 C；搭 `spark_etl.py` | 写 `prompts.py` / `tools.py` / `engine.py` + `test_cli.py` Mock 自测通过 | 建仓 + `.gitignore` + 公共文档；实现 `db.py` + 4 组路由（带临时桩） | 搭 Vue 3 + Vite + Tailwind 骨架 + Mock API + `BookCover` 与 5 页框架 | **仓库建好 + 100 本样例包入库 + 前端 Mock 可点** |
| **Day 2** | 跑完 PySpark 25.7 万行清洗去重 + 贝叶斯 Top 5,000 + `deepseek-flash` 打标补简介 | 对接 A 的 `recommender.py` 样例包，跑通 4 个工具 + “第二本加书架” | 合并 A 样例版 `recommender.py` 与 B 的 `agent/`，Swagger 测通全 14 接口 | 对接真实后端（关 Mock），跑通账号切换、首页推荐、搜索、书架、AI 对话 | **端到端最小闭环 (MVP) 提前跑通！** |
| **Day 3** | 跑完硅基流动 5,000 本向量化 + **PySpark 统计 JSON & MLlib Top-6 相似书**；替换正式数据 | 精调追问触发阈值、推荐理由、`use_profile` 隐私对比及多轮容错 | 替换 5,000 本正式库与向量，压测全接口性能与边界异常（空搜索/冷启动/重复收藏） | 打磨精装书封美学、PySpark 馆藏分析可视化卡片、`tool_trace` 折叠、加书架动效与 Toast | **5,000 本正式库全功能合龙，零阻断 Bug** |
| **Day 4** | 整理 PySpark ETL 流程截图、贝叶斯公式与清洗前后对比数据（答辩材料） | 整理 Agent 工具调用流程图与隐私开关对比演示 Case | 写项目根目录 `README.md` 启动说明、全流程回归测试、冻结 `main` 分支 | 演练答辩演示路径（建议录一段 1~2 分钟备份录屏防现场断网） | **主分支稳定冻结，答辩演练通过** |
