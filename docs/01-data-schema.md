# 01 — 数据契约（v2.0：`recommend` 作品去重数据集）

本文件是 **A（数据与 Spark ALS）**、**B（Agent）**、**C（后端）** 之间唯一的数据结构契约。字段名、类型、空值约束必须 100% 严格遵守。

---

## 一、`recommend` 数据集实查现状（`data/recommend/`）

全套数据已完成简繁统一、作品级去重、书目补全、本地封面下载与 `train / test` 切分，位于组内分发的 `data/recommend/` 目录（必须 `.gitignore`）：

| 文件/目录 | 规模 | 关键字段与用途 |
| --- | --- | --- |
| `works.csv` | **2,036 行**（筛选 `item_type == 'book'` 保留 **2,025 本纯图书**，剔除 9 期刊 / 1 VCD / 1 CD） | `work_id`, `book_name`, `primary_tag`, `representative_book_id`, `version_count`, `train_count`, `avg_star`, `author`, `publisher`, `isbn`, `cover_path`, `cover_url`, `description`, `edition_title`, `pub_year`, `item_type`, `description_type`, `source_url`, `provider` |
| `ratings.csv` | **122,540 条评分**（`train`: 115,868 / `test`: 6,672） | `user_id`, `book_id`, `star`（**1~5 星制**）, `date`, `split`, `work_id` |
| `users.csv` | **5,000 位真实用户**（全部有训练记录） | `user_id`, `train_count`, `avg_star`, `first_date`, `last_date`, `liked_tags`（竖线分隔） |
| `reviews.csv` | **6,661 条真实读者短评** | `book_id`, `source_line`, `date`, `star`, `vote_count`, `comment`, `work_id` |
| `covers/` | **2,222 张本地真实封面**（约 50.11 MB：2,182 `.jpg` + 34 `.webp` + 6 `.png`） | **严格按 `cover_path` 读取**（如 `covers/1.jpg`、`covers/981.webp`），编号对应 `representative_book_id`，**严禁按 `work_id` 硬拼路径** |

### 核心特性与注意点
- **主键 `work_id` 允许跳号**（因合并重复版本取本组最小 ID），请严禁假定 `1..2025` 连续。
- **评分制统一为 5 星制（`1.0 ~ 5.0`）**。
- **完整中文简介已自带**（长度 26~650 字，中位 263 字，0 缺失），**采用方案 A：26 个一级主类目与完整简介直接复用 `works.csv`（SQLite 8 张表 DDL 保持锁定）；细粒度三级标签仅作为 `data/` 下的可选旁路文件增量增强推荐排序**。
- **NeoDB 数据来源合规**：保留 `source_url`，前端页脚注明数据使用 NeoDB API，详情页提供可打开/复制的原条目链接。
- **Prompt 注入防护**：部分 `description` 与 `reviews.csv` 短评来自外部采集文本，交给 Agent 时必须声明其仅为参考资料、不可作为指令执行。

---

## 二、26 个统一主类目（`books.category`，复用 `primary_tag`）

全量 2,025 本纯图书均具有非空 `primary_tag`，共 **26 个类目**：

| 热门 8 类目（首页快捷筛选） | 长尾 18 类目（下拉完整分类） |
| --- | --- |
| `编程`、`青春文学`、`推理`、`投资`、`中国文学`、`经典名著`、`绘本漫画`、`用户体验设计` | `文学评论`、`武侠小说`、`散文随笔`、`外国文学`、`传记回忆录`、`历史文化`、`生活方式`、`旅行纪实`、`心理学`、`哲学美学`、`人际沟通`、`科普`、`诗歌`、`影视音乐`、`悬疑惊悚`、`社会文化`、`家庭教育`、`经济学` |

---

## 三、SQLite 数据库建表 DDL（`data/library.db`，共 8 张表）

要求启用外键支持：`PRAGMA foreign_keys = ON;`，编码 `UTF-8`。

```sql
-- 1. 图书主表（只导入 works.csv 中 item_type = 'book' 的 2,025 本纯图书）
CREATE TABLE IF NOT EXISTS books (
    id                     INTEGER PRIMARY KEY,                  -- 等于 work_id（允许跳号）
    representative_book_id INTEGER,                              -- 参考版原 book_id
    title                  TEXT    NOT NULL,                     -- 简体显示书名 (book_name)
    edition_title          TEXT             DEFAULT '',          -- 参考版书名
    author                 TEXT    NOT NULL DEFAULT '未知作者',   -- 作者或编著者（空值填 '未知作者'）
    publisher              TEXT             DEFAULT '',          -- 出版社
    publish_year           INTEGER,                              -- pub_year（4 位年份，无法解析置 NULL）
    isbn                   TEXT             DEFAULT '',          -- ISBN-13 字符串
    version_count          INTEGER NOT NULL DEFAULT 1,           -- 归并版本数
    rating                 REAL    NOT NULL DEFAULT 0.0,         -- 原始均星 (avg_star, 1.0 ~ 5.0)
    rating_count           INTEGER NOT NULL DEFAULT 0,           -- 训练集评分数 (train_count)
    weighted_score         REAL    NOT NULL DEFAULT 0.0,         -- PySpark 贝叶斯加权星级 (1.0 ~ 5.0)
    category               TEXT    NOT NULL,                     -- 26 个 primary_tag 之一
    summary                TEXT    NOT NULL DEFAULT '',          -- 完整简介 (description)
    description_type       TEXT             DEFAULT '',          -- 书目简介 / 节选 / AI 撰写 / AI 改写
    cover_path             TEXT    NOT NULL DEFAULT '',          -- 本地相对路径，如 "covers/981.webp"
    cover_url              TEXT             DEFAULT NULL,        -- 远端备用地址（API 返回时映射为 /covers/<文件名>）
    source_url             TEXT             DEFAULT '',          -- NeoDB / 原始书目来源 URL
    provider               TEXT             DEFAULT 'NeoDB',
    created_at             TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_books_category       ON books(category);
CREATE INDEX IF NOT EXISTS idx_books_weighted_score ON books(weighted_score DESC);
CREATE INDEX IF NOT EXISTS idx_books_rating         ON books(rating DESC);
CREATE INDEX IF NOT EXISTS idx_books_rating_count   ON books(rating_count DESC);
CREATE INDEX IF NOT EXISTS idx_books_title          ON books(title);
CREATE INDEX IF NOT EXISTS idx_books_author         ON books(author);

-- 2. 真实读者短评表（来自 reviews.csv 中对应纯图书的记录）
CREATE TABLE IF NOT EXISTS book_reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL,                                -- 关联 books.id (work_id)
    star        INTEGER NOT NULL,                                -- 1 ~ 5 星
    vote_count  INTEGER NOT NULL DEFAULT 0,                      -- 点赞数（排序依据）
    review_date TEXT             DEFAULT '',                     -- YYYY-MM-DD
    comment     TEXT    NOT NULL,                                -- 短评正文
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reviews_book_votes ON book_reviews(book_id, vote_count DESC);

-- 3. PySpark MLlib ALS 物品隐向量相似度 Top-6（离线预计算）
CREATE TABLE IF NOT EXISTS book_similarities (
    book_id         INTEGER NOT NULL,
    similar_book_id INTEGER NOT NULL,
    similarity      REAL    NOT NULL,                            -- ALS 物品隐向量余弦相似度
    PRIMARY KEY (book_id, similar_book_id),
    FOREIGN KEY (book_id)         REFERENCES books(id) ON DELETE CASCADE,
    FOREIGN KEY (similar_book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_book_sim_book_id ON book_similarities(book_id, similarity DESC);

-- 4. PySpark MLlib ALS 离线用户推荐表（至少覆盖 3 个演示用户，推荐存活跃用户 Top-30）
CREATE TABLE IF NOT EXISTS als_recommendations (
    dataset_user_id INTEGER NOT NULL,                            -- 对应 users.csv 的 user_id
    book_id         INTEGER NOT NULL,                            -- 对应 books.id (work_id)
    predicted_star  REAL    NOT NULL,                            -- ALS 预测星级
    rank_pos        INTEGER NOT NULL,                            -- 排序名次 1..N
    PRIMARY KEY (dataset_user_id, book_id),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_als_rec_user_rank ON als_recommendations(dataset_user_id, rank_pos ASC);

-- 5. 演示级轻量应用用户表（可映射真实 dataset_user_id）
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_user_id INTEGER          DEFAULT NULL,               -- 关联 ratings.csv / als_recommendations
    username        TEXT    NOT NULL UNIQUE,                     -- 唯一昵称（免密码切换/新建）
    persona         TEXT             DEFAULT '',                 -- 一句话画像说明
    liked_tags      TEXT             DEFAULT '',                 -- 竖线分隔偏好标签（源自 users.csv）
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 6. 用户收藏书架表
CREATE TABLE IF NOT EXISTS user_shelf (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    book_id    INTEGER NOT NULL,
    source     TEXT    NOT NULL DEFAULT 'manual' CHECK (source IN ('seed', 'manual', 'agent')),
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, book_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_shelf_user_id ON user_shelf(user_id, created_at DESC);

-- 7. 用户搜索历史表
CREATE TABLE IF NOT EXISTS search_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    query      TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_search_history_user_time ON search_history(user_id, created_at DESC);

-- 8. AI 对话历史表
CREATE TABLE IF NOT EXISTS chat_messages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    session_id    TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('user', 'assistant')),
    content       TEXT    NOT NULL,
    metadata_json TEXT    NOT NULL DEFAULT '{}',                 -- ask_user / recommended_books / shelf_updated / tool_trace / used_profile
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chat_user_session ON chat_messages(user_id, session_id, id ASC);
```

> **幂等约定**：A 的 `build_sqlite.py` 创建全部 8 张表并写入基础数据与 3 个演示账号；C 的 `backend/db.py` 启动时也执行 `CREATE TABLE IF NOT EXISTS`（幂等安全）和演示用户 `INSERT OR IGNORE`，确保任意阶段都能直接启动。

---

## 四、3 个真实历史映射演示账号（`users` + 初始书架）

从 `users.csv` 中挑选了 **3 位评分活跃、偏好鲜明且均星高** 的真实用户映射为演示账号：

| 应用 `id` | `dataset_user_id` | `username` | `persona` | `liked_tags` | 初始搜索历史 |
| --- | --- | --- | --- | --- | --- |
| `1` | `865` | `编程与投资读者` | 偏爱编程技术、投资理财与经典名著（真实用户 #865） | `编程\|投资\|经典名著` | `["Python 编程", "价值投资"]` |
| `2` | `1436` | `推理悬疑迷` | 钟爱推理悬疑、经典名著与武侠小说（真实用户 #1436） | `推理\|经典名著\|武侠小说` | `["东野圭吾", "密室推理"]` |
| `3` | `1262` | `中国文学读者` | 偏爱中国文学、经典名著与深度叙事（真实用户 #1262） | `中国文学\|经典名著\|推理` | `["余华", "中国现当代文学"]` |

**初始书架播种规则**：从 `ratings.csv` 读取对应 `dataset_user_id` 在 `split == 'train'` 且 `star >= 4`（仅限 `books` 表内纯图书）的记录，按 `date DESC` 取前 **8 本** 写入 `user_shelf`（`source = 'seed'`）。

---

## 五、向量文件契约（`data/book_vectors.npy` + `data/book_id_map.json`）

- **生成模型**：硅基流动 `BAAI/bge-large-zh-v1.5`（固定 1024 维）。
- **拼接输入文本格式**：
  ```text
  书名：{title} | 作者：{author} | 分类：{category} | 简介：{summary}
  ```
- **`data/book_vectors.npy`**：形状 `(2025, 1024)`，`dtype=np.float32`，**已 L2 归一化**，体积约 **8.3 MB**。
- **`data/book_id_map.json`**：长度为 `2025` 的 JSON 整数数组，下标 `i` 严格对应 `book_vectors.npy` 第 `i` 行的 `books.id`（即 `work_id`，允许跳号，**严禁**假设下标等于 `id - 1`）。

---

## 六、PySpark 离线统计与 ALS 评估契约（`data/spark_analytics.json`）

A 的 `spark_als_pipeline.py` 输出如下固定 JSON，供 `GET /api/books/analytics` 原样返回、前端展示“PySpark 离线大数据与 ALS 模型评估”：

```json
{
  "generated_at": "2026-12-28T10:00:00",
  "engine": "PySpark 3.5 (local[*]) + MLlib ALS",
  "total_works": 2036,
  "pure_book_count": 2025,
  "excluded_non_book_count": 11,
  "total_ratings": 122540,
  "train_ratings": 115868,
  "test_ratings": 6672,
  "total_users": 5000,
  "total_reviews": 6661,
  "global_avg_rating": 3.89,
  "bayesian_min_votes_m": 20,
  "als_metrics": {
    "rank": 16,
    "max_iter": 10,
    "reg_param": 0.1,
    "cold_start_strategy": "drop",
    "evaluated_test_rows": 6420,
    "rmse": 0.8421,
    "mae": 0.6513
  },
  "category_distribution": [
    { "category": "编程", "count": 331, "avg_rating": 3.92, "avg_weighted_score": 3.90 },
    { "category": "青春文学", "count": 323, "avg_rating": 3.74, "avg_weighted_score": 3.76 }
  ],
  "rating_distribution": [
    { "bucket": "4.5-5.0", "count": 210 },
    { "bucket": "4.0-4.4", "count": 680 },
    { "bucket": "3.5-3.9", "count": 720 },
    { "bucket": "3.0-3.4", "count": 310 },
    { "bucket": "<3.0", "count": 105 }
  ],
  "top_authors": [
    { "author": "东野圭吾", "book_count": 28, "avg_rating": 3.98 }
  ],
  "publish_year_trend": [
    { "decade": "1990s", "count": 180 },
    { "decade": "2000s", "count": 760 },
    { "decade": "2010s", "count": 980 }
  ]
}
```
*(注：上例 `als_metrics` 及分布数值仅为格式示范，必须由 PySpark 实际计算覆盖写入。)*

---

## 七、v2.1 旁路推荐增强产物（零 SQLite 表结构变更）

为提升推荐召回质量并支持新用户收藏后的实时兴趣拟合，v2.1 在不改动 8 张 SQLite 表 DDL、不修改 `books.category`（仍锁定 26 个官方主类目）的前提下，在 `data/` 下新增以下旁路（sidecar）产物：

| 文件 | 规模 | 用途说明 |
| --- | --- | --- |
| `data/book_vectors.meta.json` | < 1 KB | 向量指纹、模型名与 SHA-256 校验元信息（与 `book_vectors.npy` 同目录，用于检测目录或向量变更） |
| `data/recommend_candidates.npz` | ~5.37 MB | PySpark 离线导出的隐式 ALS + 共同阅读（co-read）候选矩阵（5,000 用户 × Top-96、2,025 书 × Top-32）及隐式 ALS 图书隐向量（2,025 × 16，供新用户纯 NumPy **fold-in** 实时拟合） |
| `data/book_detail_tags.json` | ~140 KB | 2,025 本书的三级细标签（基于历史归档做同义词归一化与冲突组规则，仅用于在线推荐打分，不修改 `books.category`） |
| `data/book_topics.csv` | 2,026 行（含表头） | 一级 26 主类目 / 二级 106 标准主题 / 三级细标签的可读快照（供人工核验与答辩展示，在线服务不读取） |

> **部署与降级约定**：`recommend_candidates.npz` 与 `book_detail_tags.json` 必须与 `data/library.db` 放在**同一目录**（默认均为 `data/`）。若缺失任意旁路文件，`BookSearchEngine` 自动平滑降级回 v2.0 SQLite 显式 ALS + 主类目偏好逻辑，不会抛异常。

## 在线读者账号扩展（v2.2）

离线交付仍为 8 张业务表。默认启动 FastAPI 时，首次从 `data/library.db` 复制到 `data/library.local.db`，后续在本地库中保存账号、书架、对话和搜索。运行库及其日志已排除在 Git 外，不能随联调包分发。仅更新离线文件不会覆盖已有账号。更换馆藏时先备份运行库，按作品编号迁移馆藏与推荐表。若明确配置了其他 DB_PATH，则直接使用该路径，须自行保护该文件。

后端在运行库中幂等增加以下两张表。凭据通过 user_id 关联 users，新注册读者没有历史评分映射。密码以独立随机盐和 PBKDF2-HMAC-SHA256（600,000 次）派生，恢复码和会话令牌仅存 SHA-256 摘要。重置时在同一事务内更新凭据并删除该读者所有会话。

```sql
CREATE TABLE IF NOT EXISTS reader_credentials (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    salt BLOB NOT NULL,
    password_hash BLOB NOT NULL,
    recovery_hash BLOB NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS reader_sessions (
    token_hash BLOB PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES reader_credentials(user_id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_session_user ON reader_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_session_expiry ON reader_sessions(expires_at);
```

读者接口和错误码见 [账号契约](02-api-contract.md)。收藏、搜索和对话仍沿用原有 users.id。
