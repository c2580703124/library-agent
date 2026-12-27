# 01 — 数据契约（Schema / 向量文件 / 统计产物 / 样例包）

本文件是 **A（数据与 Spark）**、**B（Agent）**、**C（后端）** 之间唯一的数据结构契约。字段名、类型、空值约束必须 100% 严格遵守。

---

## 一、原始数据集实查现状（`data/raw/book_excel.csv`）

开工前已对原始 CSV 完成实查，存在以下必须由 PySpark 清洗解决的问题：

- **原始行数**：257,268 行；按 `book_name` 去重后仅 **33,307 本独立图书**。
- **原始表头**：`id, book_name, rank, people_num, author, public_infos, type, public, public_time, price, rank_rank, people_num_rank, scores`
- **严重脏数据**：`type` 字段把同一批书重复塞进了完全无关的分类中（例如《银河帝国：基地七部曲》同时挂了 `科幻 / 思维 / 金融`；《古兰经注》同时挂了 `思想 / 科技 / 科学`）。**绝对不可直接信任原 `type` 字段**。
- **缺失字段**：**没有封面图 URL**、没有图书简介，只有书名/作者/出版社/出版时间/价格/评分/评价人数。
- **榜单失真**：直接按评分排序会让“只有 19 人评出 9.9 分”的冷门书排在经典前面，因此必须采用 **贝叶斯加权评分（`weighted_score`）**。

---

## 二、12 个统一主类目枚举（`books.category`）

`books.category` 必须严格属于以下 12 个字符串之一：

1. `计算机`
2. `文学小说`
3. `科幻奇幻`
4. `历史传记`
5. `心理成长`
6. `哲学宗教`
7. `经济理财`
8. `社会科学`
9. `自然科学`
10. `商业管理`
11. `艺术设计`
12. `生活科普`

---

## 三、SQLite 数据库建表 DDL（`data/library.db`）

要求启用外键支持：`PRAGMA foreign_keys = ON;`，编码 `UTF-8`。

```sql
-- 1. 图书主表（A 负责离线生成写入，B/C 只读查询）
CREATE TABLE IF NOT EXISTS books (
    id              INTEGER PRIMARY KEY,                  -- 连续正整数 1..N（与业务主键一致）
    raw_id          INTEGER,                              -- 对应原始 book_excel.csv 的 id
    title           TEXT    NOT NULL,                     -- 清洗后的书名（去首尾空白）
    author          TEXT    NOT NULL DEFAULT '未知作者',   -- 作者（多作者用 " / " 连接）
    publisher       TEXT             DEFAULT '',          -- 出版社（去除多余空格）
    publish_year    INTEGER,                              -- 提取的 4 位出版年份（如 2011），无法提取则为 NULL
    price           TEXT             DEFAULT '',          -- 价格原始规范文本（如 "99.00元"）
    rating          REAL    NOT NULL DEFAULT 0.0,         -- 原始豆瓣评分（0.0 ~ 10.0，保留 1 位小数）
    rating_count    INTEGER NOT NULL DEFAULT 0,           -- 评价人数（people_num，>= 0）
    weighted_score  REAL    NOT NULL DEFAULT 0.0,         -- PySpark 计算的贝叶斯加权分（保留 4 位小数）
    category        TEXT    NOT NULL,                     -- 12 个统一主类目之一（由 deepseek-flash 重新归类）
    tags            TEXT    NOT NULL DEFAULT '[]',        -- JSON 数组字符串，3~5 个细粒度中文标签，如 '["操作系统","经典教材","底层原理"]'
    summary         TEXT    NOT NULL DEFAULT '',          -- deepseek-flash 生成的 50~80 字中文简介
    cover_url       TEXT             DEFAULT NULL,        -- 预留可选字段；当前数据集无封面图，统一为 NULL
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_books_category       ON books(category);
CREATE INDEX IF NOT EXISTS idx_books_weighted_score ON books(weighted_score DESC);
CREATE INDEX IF NOT EXISTS idx_books_rating         ON books(rating DESC);
CREATE INDEX IF NOT EXISTS idx_books_rating_count   ON books(rating_count DESC);
CREATE INDEX IF NOT EXISTS idx_books_title          ON books(title);
CREATE INDEX IF NOT EXISTS idx_books_author         ON books(author);

-- 2. 离线预计算相似书表（A 用 PySpark MLlib TF-IDF 生成，每本书保留 Top-6）
CREATE TABLE IF NOT EXISTS book_similarities (
    book_id         INTEGER NOT NULL,
    similar_book_id INTEGER NOT NULL,
    similarity      REAL    NOT NULL,                     -- 余弦相似度（0.0 ~ 1.0，保留 4 位小数）
    PRIMARY KEY (book_id, similar_book_id),
    FOREIGN KEY (book_id)         REFERENCES books(id) ON DELETE CASCADE,
    FOREIGN KEY (similar_book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_book_sim_book_id ON book_similarities(book_id, similarity DESC);

-- 3. 演示级轻量用户表（C 负责建表和种子初始化）
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    username   TEXT NOT NULL UNIQUE,                      -- 唯一昵称（免密码切换/新建）
    persona    TEXT          DEFAULT '',                  -- 一句话人设说明（演示账号展示用）
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 4. 用户收藏书架表
CREATE TABLE IF NOT EXISTS user_shelf (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    book_id    INTEGER NOT NULL,
    source     TEXT    NOT NULL DEFAULT 'manual',         -- 'manual'（手动点击） | 'agent'（对话中让 AI 加入）
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, book_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_shelf_user_id ON user_shelf(user_id, created_at DESC);

-- 5. 用户搜索历史表
CREATE TABLE IF NOT EXISTS search_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    query      TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_search_history_user_time ON search_history(user_id, created_at DESC);

-- 6. AI 对话历史表
CREATE TABLE IF NOT EXISTS chat_messages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    session_id    TEXT    NOT NULL,                       -- 会话 ID（前端生成 UUID，或按用户默认会话）
    role          TEXT    NOT NULL CHECK (role IN ('user', 'assistant')),
    content       TEXT    NOT NULL,                       -- 文本消息正文
    metadata_json TEXT    NOT NULL DEFAULT '{}',          -- JSON 字符串：保存 ask_user / recommended_books / shelf_updated / tool_trace / used_profile
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chat_user_session ON chat_messages(user_id, session_id, id ASC);
```

> **重要协作约定**：A 构建 `data/library.db` 时同时创建全部 6 张表（即使只写入 `books`、`book_similarities` 与预置演示用户）；C 的 `backend/db.py` 启动时也应执行 `CREATE TABLE IF NOT EXISTS`（幂等安全）和演示用户 `INSERT OR IGNORE` 播种，保证无论用样例库还是正式库都能直接启动。

---

## 四、预置演示账号规范（`users` + 初始画像数据）

系统不设计密码与 JWT，预置 3 个风格鲜明的用户，方便现场切换演示 **`use_profile` 隐私开关** 和 **首页个性化推荐即时变化**：

| `id` | `username` | `persona` | 初始收藏书架方向（各 5 本） | 初始搜索历史（各 2 条） |
| --- | --- | --- | --- | --- |
| `1` | `科幻硬核控` | 偏爱硬科幻、宇宙文明与宏大叙事 | 从 `科幻奇幻` 类目选取高分代表作 5 本 | `["太空歌剧", "阿西莫夫"]` |
| `2` | `计算机学习者` | 关注操作系统、算法与工程实践 | 从 `计算机` 类目选取高分代表作 5 本 | `["计算机系统", "机器学习"]` |
| `3` | `人文历史读者` | 喜欢文学经典、历史传记与社会观察 | 从 `历史传记` / `文学小说` 选取高分代表作 5 本 | `["中国近代史", "人物传记"]` |

> 若书库中某个类目不足 5 本（例如 100 本样例包），则用 `weighted_score` 最高且未被收藏的书动态补齐，确保每个演示账号初始至少有 3~5 本收藏。

---

## 五、向量文件契约（`data/book_vectors.npy` + `data/book_id_map.json`）

- **生成模型**：硅基流动 `BAAI/bge-large-zh-v1.5`（固定 1024 维）。
- **拼接输入文本格式**（建议统一）：
  ```text
  书名：{title} | 作者：{author} | 分类：{category} | 标签：{tag1、tag2、tag3} | 简介：{summary}
  ```
- **`data/book_vectors.npy`**：
  - NumPy 数组，形状 `(N, 1024)`，`dtype=np.float32`。
  - **已做 L2 归一化**（每一行向量范数为 `1.0`，加载后仍建议做一次安全归一化防止除零）。
  - 5,000 本规模体积约 `5000 × 1024 × 4 ≈ 20.48 MB`。
- **`data/book_id_map.json`**：
  - 长度为 `N` 的 JSON 整数数组，索引 `i` 严格对应 `book_vectors.npy` 的第 `i` 行所属的 `books.id`。
  - 示例：`[1, 2, 3, 4, 5, ...]`
  - **严禁**假定“数组下标 `i` 等于 `book_id - 1`”，必须通过 `book_id_map.json` 查表映射。

---

## 六、PySpark 离线统计产物契约（`data/spark_analytics.json`）

A 的 `spark_analytics.py` 对全量清洗数据及精选 5,000 本书执行 Spark 聚合后，输出如下固定 JSON 结构，供后端 `GET /api/books/analytics` 原样返回、前端做“馆藏数据分析”展示：

```json
{
  "generated_at": "2026-12-27T18:00:00",
  "engine": "PySpark 3.5 (local[*])",
  "raw_row_count": 257268,
  "deduped_book_count": 33307,
  "selected_book_count": 5000,
  "global_avg_rating": 8.42,
  "bayesian_min_votes_m": 200,
  "category_distribution": [
    { "category": "计算机", "count": 620, "avg_rating": 8.65, "avg_weighted_score": 8.31 },
    { "category": "文学小说", "count": 580, "avg_rating": 8.58, "avg_weighted_score": 8.29 }
  ],
  "rating_distribution": [
    { "bucket": "9.0-10.0", "count": 1420 },
    { "bucket": "8.5-8.9", "count": 1850 },
    { "bucket": "8.0-8.4", "count": 1120 },
    { "bucket": "7.0-7.9", "count": 510 },
    { "bucket": "<7.0", "count": 100 }
  ],
  "top_authors": [
    { "author": "东野圭吾", "book_count": 24, "avg_rating": 8.35 }
  ],
  "publish_year_trend": [
    { "decade": "1990s", "count": 480 },
    { "decade": "2000s", "count": 1820 },
    { "decade": "2010s", "count": 2150 }
  ]
}
```

---

## 七、Day 1 联调样例包标准（100 本书）

为避免 B / C / D 干等 5,000 本全量跑完，A 必须在 Day 1 前几小时内先通过 `data_pipeline/make_sample_data.py` 产出 **100 本联调样例包**，覆盖全部 12 个主类目（每类目约 8~9 本），包含完全符合上述契约的：

1. `data/library.db`（100 本真实书名 + 打标 + 简介 + 演示相似书 + 3 个演示账号）
2. `data/book_vectors.npy`（形状 `(100, 1024)`，`float32`，可先调一次硅基流动 API 生成，仅约 15,000 Tokens）
3. `data/book_id_map.json`（长度 100）
4. `data/spark_analytics.json`（格式完全一致）

后续正式 5,000 本跑完后，只需**原地替换这 4 个文件**，B/C/D 代码一行不用改即可无缝升级。
