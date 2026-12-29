# Role A 任务书（v2.0）：数据与 PySpark MLlib ALS 算法工程师

- **负责分支**：`feat/data-spark`
- **允许修改目录**：`data_pipeline/`、`data/`（仅生成物）
- **严禁修改目录**：`agent/`、`backend/`、`frontend/` 及公共契约区
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[01-data-schema.md](../01-data-schema.md)、[03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md)

---

## 一、你的核心使命

改用已处理的 `recommend` 数据集后，你**不再需要**耗时清洗脏数据或调 LLM 批量打标补简介，而是把全部精力投入到真正硬核、答辩含金量最高的 **PySpark 大数据与推荐算法工程**：

1. **PySpark MLlib ALS 协同过滤与统计分析**：在 122,540 条真实评分（`train` 115,868 / `test` 6,672）上训练 ALS 模型、评估 RMSE/MAE、生成 Top-6 隐向量相似书与演示用户 Top-30 离线推荐、计算贝叶斯加权星级并导出 `data/spark_analytics.json`。
2. **硅基流动语义向量建库**：仅需为 **2,025 本纯图书**生成 `BAAI/bge-large-zh-v1.5` 向量矩阵（~8.3 MB，不到 40 万 Tokens，1 分钟内完成）。
3. **汇总入库与在线三路融合推荐引擎（`recommender.py`）**：**严禁 `import pyspark`**，供 B、C 零 Java 依赖调用。

> **环境准备**：从群文件/网盘获取 `recommend` 数据集放到 `data/recommend/`（确保内含 `works.csv`、`ratings.csv`、`users.csv`、`reviews.csv` 和 `covers/`）；按 `pip install -r requirements-spark.txt` 安装 PySpark 依赖，确保本机 Java 11/17 与 `JAVA_HOME` 可用。

---

## 二、分步实施计划（全流程很快，Day 1 就能交付完整正式库！）

### Step 1：`data_pipeline/spark_als_pipeline.py`（PySpark 核心引擎）
**Windows PySpark 避坑铁律**：
- 脚本开头设置 `PYSPARK_PYTHON` 与 `PYSPARK_DRIVER_PYTHON` 为 `sys.executable`；
- `SparkSession.builder.appName("LibraryALS").master("local[*]").getOrCreate()`；
- 读取 CSV 严格使用：`spark.read.options(header=True, escape='"', mode="FAILFAST").csv(path)`（确保引号转义与 UTF-8 正常）；
- **不要**在 Windows 上调用 `df.write.parquet()` / `df.write.csv()`（易因缺 `winutils.exe` 报错），所有聚合、ALS 训练、评估、相似度计算完成后，收敛结果通过 **`.toPandas()`** 落盘到 `data/intermediate/` 和 `data/spark_analytics.json`。

**核心计算任务**：
1. **过滤纯图书**：从 `works.csv` 过滤 `item_type == 'book'`，得到 **2,025 本纯图书**集合（剔除 9 期刊 / 1 VCD / 1 CD）；同步对 `ratings.csv` 和 `reviews.csv` 做 inner join 仅保留这些纯图书的交互记录。
2. **贝叶斯加权星级（5 星制）**：
   - 使用 Spark 聚合求出全局训练均星 $C$，取阈值 $m = 20$（或合理分位值）：
     $$\text{weighted\_score} = \frac{v}{v + m} \cdot R + \frac{m}{v + m} \cdot C$$
   - 其中 $v = \text{train\_count}$，$R = \text{avg\_star}$。
3. **PySpark MLlib ALS 协同过滤训练与评估**：
   - 训练集：`split == 'train'`（`user_id` int、`work_id` int、`star` float）；
   - 模型参数参考：`ALS(rank=16, maxIter=10, regParam=0.1, userCol="user_id", itemCol="work_id", ratingCol="star", coldStartStrategy="drop", nonnegative=True)`（也可简短网格调优 2~3 组取 RMSE 最优）；
   - 在 `split == 'test'` 上使用 `RegressionEvaluator` 计算真实的 **RMSE** 和 **MAE**，记录评估行数 `evaluated_test_rows`。
4. **ALS 物品隐向量 Top-6 相似书**：
   - 从 `model.itemFactors` 提取每本书的隐向量（`.toPandas()` 转成 `(N, rank)` NumPy float32 矩阵并做 L2 归一化），矩阵点积为每本纯图书求出除自身外的 **Top-6 相似书**，输出 `data/intermediate/book_similarities.csv`。
5. **ALS 离线用户推荐（`als_recommendations`）**：
   - 至少为 3 个演示用户对应的真实 `dataset_user_id`（`865`, `1436`, `1262`）——以及推荐为前 200 位活跃用户或全量 5,000 用户（用 `recommendForUserSubset` 或 `recommendForAllUsers(30)`）——预测 Top-30 纯图书并过滤训练集已看书籍，输出 `data/intermediate/als_recommendations.csv`（列：`dataset_user_id, book_id, predicted_star, rank_pos`）。
6. **统计聚合导出 `data/spark_analytics.json`**：
   - 用 Spark DataFrame 聚合 `category_distribution`（26 类目）、`rating_distribution`（5 档 5 星制区间：`4.5-5.0` / `4.0-4.4` / `3.5-3.9` / `3.0-3.4` / `<3.0`）、`top_authors`（Top 20）、`publish_year_trend`（按年代）以及 `als_metrics`；
   - 严格匹配 [01-data-schema.md](../01-data-schema.md#六pyspark-离线统计与-als-评估契约dataspark_analyticsjson) 写入 `data/spark_analytics.json`。

### Step 2：`data_pipeline/build_embeddings.py`（向量建库，约 1 分钟）
- 读取 2,025 本纯图书，按以下格式拼接文本：
  ```text
  书名：{title} | 作者：{author} | 分类：{category} | 简介：{summary}
  ```
- 调用硅基流动 `BAAI/bge-large-zh-v1.5`（读取 `.env` 中的 `EMBEDDING_*` 变量）；
- 每批 `32~64` 本，批间 `time.sleep(0.3)`，加 3 次指数退避重试；
- 输出 L2 归一化后的 `data/book_vectors.npy`（`(2025, 1024)`, `float32`, ~8.3 MB）和 `data/book_id_map.json`（严格按 `work_id` 对应）。

### Step 3：`data_pipeline/build_sqlite.py`（原子化构建 `data/library.db`）
- 严格按 [01-data-schema.md](../01-data-schema.md#三sqlite-数据库建表-ddldatalibrarydb共-8-张表) 创建全部 **8 张表**及索引；
- 导入：
  - `books`（2,025 本纯图书，保留 `cover_path` 如 `covers/981.webp` 和 `source_url`，填充 `weighted_score`）；
  - `book_reviews`（仅限纯图书对应的短评）；
  - `book_similarities`（ALS 隐向量 Top-6）；
  - `als_recommendations`（ALS 离线用户推荐）；
- 播种 3 个真实历史映射演示用户（`#865 编程与投资读者`、`#1436 推理悬疑迷`、`#1262 中国文学读者`），并从 `ratings.csv` 选取各自 `train` 集 `star >= 4` 的最近 8 本纯图书写入 `user_shelf`（`source='seed'`）+ 插入初始 `search_history`。

### Step 4：`data_pipeline/recommender.py`（在线三路融合推荐引擎）
- 严格按 [03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md#一a-暴露给-b--c-的模块data_pipelinerecommenderpy) 实现 `BookSearchEngine`：
  - **严禁 `import pyspark`**；
  - `cover_url` 统一由 `cover_path` 映射为 `"/covers/<文件名>"`；
  - `search_books`（关键词 + NumPy 向量余弦双路混合，5 星制归一化 `weighted_score / 5.0`）；
  - `recommend_for_user`（**ALS 协同过滤 + 实时书架/搜索向量 + 类目偏好 三路融合**，自动降级与冷启动兜底，生成可解释 `reason`）；
  - `get_rankings`（`weighted` / `rating` / `popular`）；
  - 属性 `vectors_loaded`、`vector_count`、`als_available` 供 `/api/health` 读取。

---

## 三、自测与验收清单

- [ ] `data/library.db` 含完整 8 张表，`books` 表精确 **2,025 行**（全为纯图书），`book_reviews` / `book_similarities` / `als_recommendations` 均非空，3 个演示账号各有 `source='seed'` 初始书架。
- [ ] `data/book_vectors.npy` 形状 `(2025, 1024)`、`dtype=float32`、无 NaN、行范数≈1.0，与 `book_id_map.json` 严格对齐且全部 ID 存在于 `books`。
- [ ] `data/spark_analytics.json` 含真实计算出的 `als_metrics`（`rmse`、`mae`、`evaluated_test_rows`）及 26 类目分布、5 星制评分区间桶。
- [ ] 脱离 Java/Spark 环境运行以下自测命令全部通过：
  ```bash
  python -c "from data_pipeline.recommender import BookSearchEngine; e=BookSearchEngine(); print('search:', len(e.search_books('适合新手的Python入门', top_k=5))); print('rank:', len(e.get_rankings('weighted', limit=5))); print('rec:', e.recommend_for_user(1, 865, [1], ['Python'], limit=5)['strategy'])"
  ```
- [ ] 将 `EMBEDDING_API_KEY` 临时置空后调用 `e.search_books('推理', mode='hybrid')` 能平滑降级返回关键词结果而不崩溃。
- [ ] 所有 `cover_url` 均形如 `/covers/<文件名>`，与 `data/recommend/covers/` 真实文件一一对应。

---

## 四、v2.1 增强交付说明（已合入方案）

针对原始数据集标签粒度偏粗的问题，Role A 在保持 v2.0 SQLite 8 表、26 主类目与全部对外契约不变的前提下，已完成以下旁路增强（零跨目录改动）：

- **新增 3 个旁路产物（位于 `data/`）**：
  - `data/recommend_candidates.npz`（~5.37 MB）：隐式 ALS + 共同阅读候选矩阵与隐式 ALS 图书隐向量（供新用户纯 NumPy fold-in）。
  - `data/book_detail_tags.json`：2,025 本书的三级细标签（同义词归一化 + 冲突组隔离）。
  - `data/book_topics.csv`（2,026 行）：一级 26 主类目 / 二级 106 标准主题 / 三级细标签可读快照（仅作查阅与答辩展示，在线服务不读）。
  - （另含 `data/book_vectors.meta.json` 向量校验元信息。）
- **新增脚本与模块（均位于 `data_pipeline/`）**：
  - 离线（仅 `build_recall.py` 使用 PySpark）：`build_recall.py`（隐式 ALS + 共同阅读召回与图书因子导出）、`build_topics.py`（导出 `book_topics.csv`）、`evaluate_fusion.py` / `evaluate_topics.py`（离线召回与三级标签对比评估）。
  - 在线旁路索引（**严禁 `import pyspark`**）：`recall.py`、`detail_tags.py`、`standard_topics.py`（106 标准主题规则词表）。
  - 回归测试：`test_recommender.py`（校验 8 表 DDL 与 `docs/01-data-schema.md` 一致性、外键、向量及降级逻辑）。
