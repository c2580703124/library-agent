# Role A 任务书：数据与 PySpark 算法工程师

- **负责分支**：`feat/data-spark`
- **允许修改目录**：`data_pipeline/`、`data/`（仅生成物）
- **严禁修改目录**：`agent/`、`backend/`、`frontend/` 及公共契约区
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[01-data-schema.md](../01-data-schema.md)、[03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md)

---

## 一、你的核心使命

你是本项目**唯一需要安装和运行 PySpark / Java 环境**的成员。你的工作为全组提供两类核心资产：
1. **离线数据资产**：基于 25.7 万行 `book_excel.csv`，用 **PySpark** 清洗去重 + 贝叶斯加权选 5,000 本 → 用 **`deepseek-flash`** 重新打标补简介 → 用硅基流动 **`BAAI/bge-large-zh-v1.5`** 建向量库 → 用 **PySpark** 做统计分析与 **MLlib TF-IDF 相似书预计算**。
2. **在线推荐与检索引擎（`data_pipeline/recommender.py`）**：纯 Python + SQLite + NumPy 实现，**绝对禁止 `import pyspark`**，供 B 和 C 直接调用。

---

## 二、分步实施计划（严格按顺序推进）

### Step 1（Day 1 最优先，防阻塞）：`data_pipeline/make_sample_data.py`
**目标**：用 1~2 小时快速产出 **100 本联调样例包**，让 B、C、D 立刻开工，不要等 5,000 本全量跑完！
- 读取 `data/raw/book_excel.csv`（或内置小样本清洗），挑选覆盖 12 个主类目、共 100 本代表性书目；
- 可批量调 4~5 次 `deepseek-flash` 打标 + 补简介，再调 2 批硅基流动 Embedding 生成 `(100, 1024)` 向量；
- 写出完全符合 [01-data-schema.md](../01-data-schema.md) 的 4 个文件：
  - `data/library.db`（包含全部 6 张表 + 100 本书 + 简单相似书 + 3 个演示用户与初始书架/搜索历史）
  - `data/book_vectors.npy`（`(100, 1024)`，`float32`，L2 归一化）
  - `data/book_id_map.json`（长度 100）
  - `data/spark_analytics.json`
- 完成后立刻提交给组长 C 同步给全组。

### Step 2：PySpark 分布式 ETL 与贝叶斯选书 `data_pipeline/spark_etl.py`
**Windows PySpark 避坑铁律**：
- 使用 `SparkSession.builder.appName("LibraryETL").master("local[*]").getOrCreate()`；
- 在脚本开头设置 `PYSPARK_PYTHON` 和 `PYSPARK_DRIVER_PYTHON` 为 `sys.executable`；
- **不要**在 Windows 上调用 `df.write.parquet()` 或 `df.write.csv()`（容易因缺少 `winutils.exe` / `hadoop.dll` 报错 `UnsatisfiedLinkError`）；
- 所有 25.7 万行的清洗、正则提取、窗口去重、聚合计算都在 Spark DataFrame/Spark SQL 内完成，最终筛选出 5,000 行后用 **`.toPandas()`** 落盘到本地 `data/intermediate/selected_5000.csv` 或 JSONL。

**核心清洗与算法逻辑**：
1. 读取 `data/raw/book_excel.csv`（`header=True, inferSchema=False, multiLine=True, escape='"'`）。
2. 字段清洗：
   - 去除 `book_name`、`author`、`public` 首尾空白；过滤书名为空或明显非图书噪音；
   - `rank` 转 float（限定 `0 < rank <= 10`），`people_num` 转 int（`>= 0`）；
   - 正则从 `public_time` 中提取 4 位年份 `publish_year`（限定 `1900 <= year <= 2026`，否则置 `NULL`）。
3. **跨类目去重（解决脏数据）**：
   - 使用 `Window.partitionBy(lower(trim(col("book_name")))).orderBy(col("people_num").desc(), col("rank").desc())` + `row_number() == 1`，保留每本书评价人数最多的代表版本（若同名不同作者可按 `(norm_title, norm_author)` 分区，或按规范化书名做合理去重，避免重复刷榜）。
4. **PySpark 贝叶斯加权评分计算**（解决 19 人评 9.9 分排第一的失真问题）：
   - 用 Spark 聚合求出全量去重书库的全局均分 $C$ 和阈值 $m$（如取 `people_num` 高分位或固定 `m = 200`）：
     $$\text{weighted\_score} = \frac{v}{v + m} \cdot R + \frac{m}{v + m} \cdot C$$
   - 其中 $v = \text{rating\_count}$，$R = \text{rating}$。
5. 按 `weighted_score DESC` 选取 **Top 5,000 本精品书**（可兼顾适当多样化，如过滤过于偏门的外语教材重复版），同时导出全局统计指标（`raw_row_count`, `deduped_book_count`, `global_avg_rating`, `bayesian_min_votes_m`）供 Step 5 复用。

### Step 3：`deepseek-flash` 批量打标与补简介 `data_pipeline/llm_enrich.py`
**目标**：修正原始脏 `type`，为 5,000 本书重新生成高质量结构化标签和中文简介。
- **输入**：`selected_5000.csv`；
- **输出**：`data/intermediate/enriched_5000.jsonl`（**必须支持断点续传**：启动时读取已有 `raw_id`，跳过已完成条目，每批完成后立即 append 写入）；
- **批处理参数**：
  - 每批打包 **20~25 本书**（只需约 200~250 次 API 请求），并发度控制在 `3~5`（`ThreadPoolExecutor`）；
  - 调用 `deepseek-flash`（读取 `.env` 中的 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`），要求返回严格 JSON 数组（建议开启 `response_format={"type": "json_object"}` 并包裹 `{"items": [...]}`）；
  - 每本书输出字段：
    - `raw_id`: int
    - `category`: **严格限定 12 个主类目枚举之一**（解析后代码校验，非法值兜底归类）
    - `tags`: 3~5 个精炼中文标签（如 `["硬科幻", "太空歌剧", "宇宙文明"]`）
    - `summary`: 50~80 字客观流畅的中文内容简介（不要写“本书暂无简介”）
- **异常重试**：单批失败指数退避重试 3 次；仍失败的条目单独记录并支持单条补跑。

### Step 4：硅基流动批量向量化 `data_pipeline/build_embeddings.py`
- 按 [01-data-schema.md](../01-data-schema.md#五向量文件契约databook_vectorsnpy--databook_id_mapjson) 格式拼接每本书的输入文本；
- 调用硅基流动 `BAAI/bge-large-zh-v1.5`（读取 `.env` 中的 `EMBEDDING_*` 变量）；
- **批次与限流**：每批 `32~64` 本，批间 `time.sleep(0.3~0.5)`，遇 `429` 或网络抖动指数退避重试；
- 输出 L2 归一化后的 `data/book_vectors.npy`（`shape=(N, 1024), dtype=float32`）和 `data/book_id_map.json`（顺序必须与 SQLite `books.id` 严格一一对应）。

### Step 5：PySpark 统计分析 + MLlib 离线相似书 `data_pipeline/spark_analytics.py`
**产出 1：`data/spark_analytics.json`**
- 基于清洗去重后的数据及打标后的 5,000 本书，用 Spark DataFrame 聚合计算：
  - `category_distribution`（12 类目书量、均分、平均加权分）
  - `rating_distribution`（5 个评分区间桶）
  - `top_authors`（上榜数量 Top 20 作者及均分）
  - `publish_year_trend`（按年代 `1980s` / `1990s` / `2000s` / `2010s` / `2020s` 统计）
- 严格匹配 [01-data-schema.md](../01-data-schema.md#六pyspark-离线统计产物契约dataspark_analyticsjson) 结构，通过 `.toPandas()` 转为 JSON 写入。

**产出 2：PySpark MLlib TF-IDF 离线相似书（写入 `book_similarities`）**
- 使用 `pyspark.ml.feature`：`RegexTokenizer` / 中文简单切词（推荐直接把 `tags` 空格拼接 + `title`/`summary` 用 `jieba` 预切词成 `tokens` 列，再用 Spark `CountVectorizer` / `HashingTF` + `IDF` + `Normalizer`）；
- 对归一化后的稀疏/稠密特征计算余弦相似度（可用 `BucketedRandomProjectionLSH` 或分块矩阵点积），为每本书提取除自身外的 **Top-6 相似书**；
- 最终输出 `data/intermediate/book_similarities.csv`（列：`book_id, similar_book_id, similarity`），供 `build_sqlite.py` 写入 `book_similarities` 表。

### Step 6：汇总入库 `data_pipeline/build_sqlite.py` 与在线推荐引擎 `data_pipeline/recommender.py`
- `build_sqlite.py`：原子化构建 `data/library.db`（建齐全部 6 张表 + 索引，导入 `books`、`book_similarities`，并播种 3 个演示用户及其初始收藏/搜索历史）。
- `recommender.py`：严格按照 [03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md#一a-暴露给-b--c-的模块data_pipelinerecommenderpy) 实现 `BookSearchEngine` 类（`search_books`、`recommend_for_user`、`get_rankings`），**零 `pyspark` 导入**，内置 Embedding API 超时/缺失自动降级为关键词检索的兜底逻辑。

---

## 三、自测与验收清单

- [ ] `data/library.db` 表结构与 [01-data-schema.md](../01-data-schema.md) 完全一致，所有 5,000 本书（样例阶段 100 本）的 `category` 均落在 12 个枚举内，`tags` 可正常 `json.loads()`，`summary` 非空。
- [ ] `data/book_vectors.npy` 形状为 `(N, 1024)`、`dtype=float32`、无 NaN、行范数≈1.0，与 `book_id_map.json` 长度一致且所有 ID 存在于 `books` 表。
- [ ] `data/spark_analytics.json` 字段完整、可被 `json.load()` 解析，包含 PySpark 引擎标识及真实聚合统计数。
- [ ] `book_similarities` 表每本书有 Top-6 相似书（无自身匹配 `book_id == similar_book_id`）。
- [ ] 脱离 Java/Spark 环境执行以下自测命令全部通过：
  ```bash
  python -c "from data_pipeline.recommender import BookSearchEngine; e=BookSearchEngine(); print('search:', len(e.search_books('像三体一样宏大的科幻', top_k=5))); print('rank:', len(e.get_rankings('weighted', limit=5))); print('rec:', e.recommend_for_user(1, [1,2], ['科幻'], limit=5)['strategy'])"
  ```
- [ ] 将 `EMBEDDING_API_KEY` 临时置空后再次执行 `e.search_books('计算机', mode='hybrid')`，能正常降级返回关键词结果而不抛异常。
