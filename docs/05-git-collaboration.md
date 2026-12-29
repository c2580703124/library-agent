# 05 — Git 协作规范与 4 天联调里程碑（v2.0）

4 个人各自用 AI Agent 写代码时，**代码冲突 90% 来自越界修改和忘记同步主分支**。本手册采用最简单稳健的 **“受保护 `main` + 个人功能分支 + PR 合并”** 模式。

---

## 一、`.gitignore` 必配清单（已随仓库初始化）

仓库根目录 `.gitignore` 已忽略以下内容：
- **密钥**：`.env`、`.env.local`、`.env.*.local`
- **数据集原件与 50MB 封面图**：`data/recommend/`、`data/raw/*`（保留 `.gitkeep`）、`data/intermediate/`、`*.zip`、`*.tar.gz`
- **运行时/构建缓存**：`__pycache__/`、`.venv/`、`metastore_db/`、`spark-warehouse/`、`frontend/node_modules/`、`frontend/dist/`

### 数据集与产物分发策略
| 资产 | 大小 | 分发方式 |
| --- | --- | --- |
| `data/recommend/`（含 2,222 张本地封面 `covers/`） | ~60 MB | **群文件 / 网盘分发**（严禁提交 Git），全员解压放到本地 `data/recommend/` |
| `data/library.db`（2,025 本纯图书 + 短评 + ALS 表） | ~13.5 MB | 已提交进 Git，全员 `git pull` 即用 |
| `data/book_vectors.npy` + `data/book_vectors.meta.json`（2,025 × 1024 float32 + 校验元信息） | ~8.3 MB | 已提交进 Git（远低于 GitHub 单文件 100MB 限制） |
| `data/recommend_candidates.npz`（v2.1 隐式 ALS + 共同阅读候选与图书隐向量） | ~5.4 MB | 已提交进 Git，须与 `data/library.db` 保持同目录 |
| `data/book_detail_tags.json` / `data/book_topics.csv` / `data/book_id_map.json` / `data/spark_analytics.json` | < 500 KB（合计） | 已提交进 Git，全员 `git pull` 即用 |

---

## 二、分支策略与命名约定

- `main`：**稳定主分支**，随时可启动演示，**禁止任何人直接 `git push origin main`**。

| 成员 | 分支名 | 独占写入目录 |
| --- | --- | --- |
| A（数据与 PySpark ALS） | `feat/data-spark` | `data_pipeline/`、`data/`（产出物） |
| B（AI Agent） | `feat/agent` | `agent/` |
| C（后端 + 组长） | `feat/backend` | `backend/` 及公共契约区 |
| D（前端） | `feat/frontend` | `frontend/` |

---

## 三、每日开发与 PR 合并标准 5 步流

```bash
# 1. 开工前：先拉取最新 main 并同步到自己分支
git checkout main
git pull origin main
git checkout feat/<你的分支名>
git merge main

# 2. 在自己的独占目录里用 AI Agent 开发并本地自测

# 3. 红线自查：绝对不能出现 .env、data/recommend/ 或别人的目录！
git status

# 4. 提交并推送到自己的远程分支
git add <你的目录>
git commit -m "feat(agent): 实现 ask_user 选项卡片与 add_to_shelf 映射"
git push origin feat/<你的分支名>

# 5. 在 GitHub 上提 Pull Request (PR) -> 目标分支 main
#    由组长 C 审阅并合并；合并后全员重复第 1 步拉取最新代码。
```

### 组长 C 审阅 PR 快速检查表
- [ ] `Files changed` 里是否**只包含该成员允许修改的目录**？
- [ ] 有没有误提交 `.env`、`data/recommend/`、`covers/`、`node_modules/`、`__pycache__/`？
- [ ] 是否私自修改了 API 字段、5 星制评分、SQLite 表字段或函数签名？
- [ ] 本地拉下合并后能否跑通对应自测命令？

---

## 四、公共契约变更流程

1. 严禁个人直接在自己分支修改 `docs/`、`shared/` 或硬改接口；
2. 群内发说明：`【契约变更】接口/表名 + 改动内容 + 影响角色`；
3. 组长 C 统一更新 `docs/01~03` 与 `shared/` 并推送到 `main`；
4. 全员 `git pull && git merge main`，提醒各自的 AI Agent 重读更新后的契约文档。

---

## 五、常见事故急救命令

- **误提交 `.env`**：`git rm --cached .env && git commit -m "chore: remove .env" && git push`（**并立即去 DeepSeek / 硅基流动后台重置 API Key！**）
- **AI 误改他人目录**：`git checkout main -- <他人目录>/`
- **合并冲突**：非本人目录文件直接 `git checkout --theirs <文件> && git add <文件>`；有疑问联系组长 C，禁止 `git push --force`。

---

## 六、4 天敏捷开发与每日联调检查表

| 天数 | A（数据 & Spark ALS） | B（Agent） | C（后端 & 组长） | D（前端） | 当日验收里程碑 |
| --- | --- | --- | --- | --- | --- |
| **Day 1** | 跑完 `spark_als_pipeline.py`（ALS 评估 + 相似书 + 离线推荐 + 统计 JSON）& `build_embeddings.py`（8.3MB）& `build_sqlite.py` | 写 `prompts.py` / `tools.py` / `engine.py` + `test_cli.py` Mock 自测通过 | 分发 `data/recommend/`；实现 `db.py`（8 表 + 3 真实账号）+ 14 路由 + `/covers` 静态挂载 | 搭 Vue 3 + Vite + Tailwind 骨架、代理 `/api` 与 `/covers`、Mock 数据 + 5 页框架 | **真实 2,025 本库 + ALS 产物 + 后端/前端框架就绪** |
| **Day 2** | 完成并自测 `recommender.py`（三路融合 + 降级兜底），PR 合入 `main` | 对接真实 `BookSearchEngine` + `get_book_detail`（含短评），跑通 4 工具与“把第二本加到书架” | 合并 A 的 `recommender.py` 与 B 的 `agent/`，Swagger 测通全部 14 接口与 `/covers/` 图片 | 关闭 Mock 对接真实后端，跑通真实封面、账号切换、首页三路推荐、短评、AI 对话 | **全功能端到端最小闭环 (MVP) 提前跑通！** |
| **Day 3** | 可选调优 ALS `rank/regParam` 对比 RMSE 并记录实验表（答辩超加分） | 精调追问触发、短评引用质量、`use_profile` 隐私对比与防注入测试 | 全接口边界压测（冷启动新用户、缺向量降级、重复加书架、不存在 ID 404） | 打磨精装兜底美学、PySpark ALS 指标看板、`tool_trace` 折叠、NeoDB 来源标注与页脚 | **全流程体验打磨完成，零阻断 Bug** |
| **Day 4** | 整理 PySpark ALS 架构图、RMSE/MAE 对比实验截图（答辩材料） | 整理 Agent Tool Calling 流程图与隐私开关对比 Case | 全流程回归测试、核对 `README.md` 与冻结 `main` 分支 | 演练答辩演示路径（录一段 1~2 分钟备份录屏防现场断网） | **主分支稳定冻结，答辩演练通过** |
