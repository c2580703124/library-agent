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
