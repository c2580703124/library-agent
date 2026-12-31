"""SQLite 馆藏、读者和登录状态的存储。"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from dotenv import load_dotenv

from shared.constants import (
    BOOK_CATEGORIES,
    DEFAULT_BOOK_ID_MAP_PATH,
    DEFAULT_COVERS_DIR,
    DEFAULT_DB_PATH,
    DEFAULT_SPARK_ANALYTICS_PATH,
    DEFAULT_VECTORS_PATH,
    DEMO_USERS,
)

import os

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env")

_CATEGORY_ORDER: dict[str, int] = {cat: idx for idx, cat in enumerate(BOOK_CATEGORIES)}

SCHEMA_DDL = """
-- 1. 图书主表（只导入 works.csv 中 item_type = 'book' 的 2,025 本纯图书）
CREATE TABLE IF NOT EXISTS books (
    id                     INTEGER PRIMARY KEY,
    representative_book_id INTEGER,
    title                  TEXT    NOT NULL,
    edition_title          TEXT             DEFAULT '',
    author                 TEXT    NOT NULL DEFAULT '未知作者',
    publisher              TEXT             DEFAULT '',
    publish_year           INTEGER,
    isbn                   TEXT             DEFAULT '',
    version_count          INTEGER NOT NULL DEFAULT 1,
    rating                 REAL    NOT NULL DEFAULT 0.0,
    rating_count           INTEGER NOT NULL DEFAULT 0,
    weighted_score         REAL    NOT NULL DEFAULT 0.0,
    category               TEXT    NOT NULL,
    summary                TEXT    NOT NULL DEFAULT '',
    description_type       TEXT             DEFAULT '',
    cover_path             TEXT    NOT NULL DEFAULT '',
    cover_url              TEXT             DEFAULT NULL,
    source_url             TEXT             DEFAULT '',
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
    book_id     INTEGER NOT NULL,
    star        INTEGER NOT NULL,
    vote_count  INTEGER NOT NULL DEFAULT 0,
    review_date TEXT             DEFAULT '',
    comment     TEXT    NOT NULL,
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reviews_book_votes ON book_reviews(book_id, vote_count DESC);

-- 3. PySpark MLlib ALS 物品隐向量相似度 Top-6（离线预计算）
CREATE TABLE IF NOT EXISTS book_similarities (
    book_id         INTEGER NOT NULL,
    similar_book_id INTEGER NOT NULL,
    similarity      REAL    NOT NULL,
    PRIMARY KEY (book_id, similar_book_id),
    FOREIGN KEY (book_id)         REFERENCES books(id) ON DELETE CASCADE,
    FOREIGN KEY (similar_book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_book_sim_book_id ON book_similarities(book_id, similarity DESC);

-- 4. PySpark MLlib ALS 离线用户推荐表
CREATE TABLE IF NOT EXISTS als_recommendations (
    dataset_user_id INTEGER NOT NULL,
    book_id         INTEGER NOT NULL,
    predicted_star  REAL    NOT NULL,
    rank_pos        INTEGER NOT NULL,
    PRIMARY KEY (dataset_user_id, book_id),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_als_rec_user_rank ON als_recommendations(dataset_user_id, rank_pos ASC);

-- 5. 演示级轻量应用用户表（可映射真实 dataset_user_id）
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_user_id INTEGER          DEFAULT NULL,
    username        TEXT    NOT NULL UNIQUE,
    persona         TEXT             DEFAULT '',
    liked_tags      TEXT             DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 仅在线服务使用，不写回分发给组员的馆藏库。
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
    metadata_json TEXT    NOT NULL DEFAULT '{}',
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chat_user_session ON chat_messages(user_id, session_id, id ASC);
"""


def _resolve_path(raw: str) -> Path:
    path = Path(raw)
    if path.is_absolute():
        return path
    return (REPO_ROOT / path).resolve()


def get_db_path() -> str:
    source = _resolve_path(os.getenv("DB_PATH", DEFAULT_DB_PATH))
    if source.resolve() == _resolve_path("data/library.db"):
        return str(source.with_name("library.local.db"))
    return str(source)


def prepare_runtime_db() -> str:
    """首次启动复制随仓库分发的书库。重启时绝不覆盖已有账号。"""
    import tempfile

    dest = Path(get_db_path())
    seed = _resolve_path("data/library.db")
    if dest != seed.with_name("library.local.db") or dest.exists() or not seed.exists():
        return str(dest)
    # 先写独立临时文件，再以排他方式发布，避免多进程看到未完成的数据库。
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=dest.name, delete=False) as f:
        tmp = Path(f.name)
    try:
        from contextlib import closing
        with closing(get_connection(str(seed))) as src, closing(get_connection(str(tmp))) as out:
            src.backup(out)
        try:
            os.link(tmp, dest)
        except FileExistsError:
            pass
    finally:
        tmp.unlink(missing_ok=True)
    return str(dest)


def get_covers_dir() -> Path:
    return _resolve_path(os.getenv("COVERS_DIR", DEFAULT_COVERS_DIR))


def get_vectors_path() -> str:
    return str(_resolve_path(os.getenv("VECTORS_PATH", DEFAULT_VECTORS_PATH)))


def get_book_id_map_path() -> str:
    return str(_resolve_path(os.getenv("BOOK_ID_MAP_PATH", DEFAULT_BOOK_ID_MAP_PATH)))


def get_spark_analytics_path() -> Path:
    return _resolve_path(os.getenv("SPARK_ANALYTICS_PATH", DEFAULT_SPARK_ANALYTICS_PATH))


def get_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


def format_cover_url(cover_path: str | None) -> str | None:
    """将数据库 cover_path（如 'covers/981.webp'）映射为 '/covers/981.webp'。严禁按 work_id 拼接。"""
    if not cover_path:
        return None
    normalized = str(cover_path).strip().replace("\\", "/")
    if not normalized:
        return None
    filename = normalized.rsplit("/", 1)[-1].strip()
    if not filename:
        return None
    return f"/covers/{filename}"


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    resolved = str(_resolve_path(db_path)) if db_path else get_db_path()
    conn = sqlite3.connect(resolved, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def _managed_conn(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | None = None) -> None:
    """幂等建立馆藏、账号与会话表及索引，并幂等播种 3 个真实映射演示账号及初始搜索词。"""
    resolved = _resolve_path(db_path) if db_path else Path(get_db_path())
    resolved.parent.mkdir(parents=True, exist_ok=True)

    with _managed_conn(str(resolved)) as conn:
        conn.executescript(SCHEMA_DDL)
        for demo in DEMO_USERS:
            conn.execute(
                """
                INSERT OR IGNORE INTO users (id, dataset_user_id, username, persona, liked_tags)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    demo["id"],
                    demo["dataset_user_id"],
                    demo["username"],
                    demo["persona"],
                    demo["liked_tags"],
                ),
            )
            user_row = conn.execute(
                "SELECT id FROM users WHERE username = ?", (demo["username"],)
            ).fetchone()
            if user_row is not None:
                uid = int(user_row["id"])
                cnt = conn.execute(
                    "SELECT COUNT(*) AS c FROM search_history WHERE user_id = ?", (uid,)
                ).fetchone()["c"]
                if cnt == 0:
                    for q in demo.get("seed_queries", ()):
                        if q and str(q).strip():
                            conn.execute(
                                "INSERT INTO search_history (user_id, query) VALUES (?, ?)",
                                (uid, str(q).strip()),
                            )


def _clamp_star(val: Any) -> float:
    try:
        num = float(val or 0.0)
    except (TypeError, ValueError):
        return 0.0
    if num < 0.0:
        return 0.0
    if num > 5.0:
        return 5.0
    return round(num, 4)


def row_to_book_card(
    row: sqlite3.Row | dict[str, Any],
    *,
    in_shelf: bool | None = None,
    match_score: float | None = None,
    reason: str | None = None,
    index: int | None = None,
) -> dict[str, Any]:
    data = dict(row)
    cover_url = format_cover_url(data.get("cover_path"))
    if cover_url is None and isinstance(data.get("cover_url"), str) and data["cover_url"].startswith("/covers/"):
        cover_url = data["cover_url"]

    card: dict[str, Any] = {
        "index": index,
        "id": int(data["id"]),
        "title": data.get("title") or "",
        "author": data.get("author") or "未知作者",
        "publisher": data.get("publisher") or "",
        "publish_year": int(data["publish_year"]) if data.get("publish_year") is not None else None,
        "isbn": data.get("isbn") or "",
        "rating": _clamp_star(data.get("rating")),
        "rating_count": int(data.get("rating_count") or 0),
        "weighted_score": _clamp_star(data.get("weighted_score")),
        "category": data.get("category") or "",
        "summary": data.get("summary") or "",
        "cover_url": cover_url,
        "source_url": data.get("source_url") or "",
        "in_shelf": in_shelf,
        "match_score": round(float(match_score), 4) if match_score is not None else None,
        "reason": reason,
    }
    return card


def row_to_book_detail(
    row: sqlite3.Row | dict[str, Any],
    *,
    in_shelf: bool | None = None,
) -> dict[str, Any]:
    data = dict(row)
    detail = row_to_book_card(data, in_shelf=in_shelf)
    detail["edition_title"] = data.get("edition_title") or ""
    detail["version_count"] = int(data.get("version_count") or 1)
    detail["description_type"] = data.get("description_type") or ""
    detail["provider"] = data.get("provider") or "NeoDB"
    return detail


def get_book_count(db_path: str | None = None) -> int:
    with _managed_conn(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS c FROM books").fetchone()
        return int(row["c"]) if row else 0


def has_als_recommendations(db_path: str | None = None) -> bool:
    with _managed_conn(db_path) as conn:
        row = conn.execute("SELECT 1 FROM als_recommendations LIMIT 1").fetchone()
        return row is not None


def _row_to_user_info(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "dataset_user_id": int(row["dataset_user_id"]) if row["dataset_user_id"] is not None else None,
        "username": row["username"],
        "persona": row["persona"] or "",
        "liked_tags": row["liked_tags"] or "",
        "shelf_count": int(row["shelf_count"] or 0),
        "created_at": row["created_at"] or "",
    }


def list_users(db_path: str | None = None) -> list[dict[str, Any]]:
    with _managed_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.dataset_user_id, u.username, u.persona, u.liked_tags, u.created_at,
                   COUNT(s.id) AS shelf_count
            FROM users u
            LEFT JOIN user_shelf s ON s.user_id = u.id
            GROUP BY u.id
            ORDER BY u.id ASC
            """
        ).fetchall()
        return [_row_to_user_info(r) for r in rows]


def get_user(user_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    with _managed_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.id, u.dataset_user_id, u.username, u.persona, u.liked_tags, u.created_at,
                   COUNT(s.id) AS shelf_count
            FROM users u
            LEFT JOIN user_shelf s ON s.user_id = u.id
            WHERE u.id = ?
            GROUP BY u.id
            """,
            (user_id,),
        ).fetchone()
        return _row_to_user_info(row) if row else None


def get_or_create_user(
    username: str,
    persona: str = "",
    db_path: str | None = None,
) -> tuple[dict[str, Any], bool]:
    clean_name = username.strip()
    clean_persona = persona.strip()
    with _managed_conn(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?", (clean_name,)
        ).fetchone()
        if existing is not None:
            uid = int(existing["id"])
            created = False
        else:
            cur = conn.execute(
                """
                INSERT INTO users (dataset_user_id, username, persona, liked_tags)
                VALUES (NULL, ?, ?, '')
                """,
                (clean_name, clean_persona),
            )
            uid = int(cur.lastrowid)
            created = True

        row = conn.execute(
            """
            SELECT u.id, u.dataset_user_id, u.username, u.persona, u.liked_tags, u.created_at,
                   COUNT(s.id) AS shelf_count
            FROM users u
            LEFT JOIN user_shelf s ON s.user_id = u.id
            WHERE u.id = ?
            GROUP BY u.id
            """,
            (uid,),
        ).fetchone()
        return _row_to_user_info(row), created


def get_categories(db_path: str | None = None) -> list[dict[str, Any]]:
    counts: dict[str, int] = {cat: 0 for cat in BOOK_CATEGORIES}
    with _managed_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT category, COUNT(*) AS cnt FROM books GROUP BY category"
        ).fetchall()
        for r in rows:
            cat = r["category"]
            if cat:
                counts[cat] = int(r["cnt"])
    items = [{"category": cat, "count": cnt} for cat, cnt in counts.items()]
    items.sort(key=lambda x: (-x["count"], _CATEGORY_ORDER.get(x["category"], 999), x["category"]))
    return items


def get_user_shelf_book_ids(user_id: int, db_path: str | None = None) -> list[int]:
    with _managed_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT book_id FROM user_shelf WHERE user_id = ? ORDER BY created_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        return [int(r["book_id"]) for r in rows]


def get_user_shelf_book_id_set(user_id: int, db_path: str | None = None) -> set[int]:
    return set(get_user_shelf_book_ids(user_id, db_path=db_path))


def _fetch_reviews(conn: sqlite3.Connection, book_id: int, limit: int = 5) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, star, vote_count, review_date, comment
        FROM book_reviews
        WHERE book_id = ?
        ORDER BY vote_count DESC, id ASC
        LIMIT ?
        """,
        (book_id, limit),
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "star": int(r["star"]),
            "vote_count": int(r["vote_count"] or 0),
            "review_date": r["review_date"] or "",
            "comment": r["comment"] or "",
        }
        for r in rows
    ]


def get_book_detail(
    book_id: int,
    user_id: int | None = None,
    db_path: str | None = None,
) -> dict[str, Any] | None:
    with _managed_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if row is None:
            return None

        shelf_set: set[int] = set()
        if user_id is not None:
            shelf_rows = conn.execute(
                "SELECT book_id FROM user_shelf WHERE user_id = ?", (user_id,)
            ).fetchall()
            shelf_set = {int(r["book_id"]) for r in shelf_rows}

        book_dict = row_to_book_detail(
            row,
            in_shelf=(book_id in shelf_set) if user_id is not None else False,
        )
        reviews = _fetch_reviews(conn, book_id, limit=5)

        sim_rows = conn.execute(
            """
            SELECT b.*, s.similarity
            FROM book_similarities s
            JOIN books b ON b.id = s.similar_book_id
            WHERE s.book_id = ?
            ORDER BY s.similarity DESC
            LIMIT 6
            """,
            (book_id,),
        ).fetchall()
        similar_books = [
            row_to_book_card(
                sr,
                in_shelf=(int(sr["id"]) in shelf_set) if user_id is not None else False,
                match_score=float(sr["similarity"]),
            )
            for sr in sim_rows
        ]
        return {
            "book": book_dict,
            "reviews": reviews,
            "similar_books": similar_books,
        }


def get_book_detail_for_agent(book_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    """供 Agent 的 db_callbacks['get_book_detail'] 使用，扁平返回书目详情并附带 Top-5 高赞短评。"""
    with _managed_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if row is None:
            return None
        detail = row_to_book_detail(row, in_shelf=None)
        detail["reviews"] = _fetch_reviews(conn, book_id, limit=5)
        return detail


def get_user_shelf(user_id: int, db_path: str | None = None) -> list[dict[str, Any]]:
    with _managed_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT s.book_id, s.source, s.created_at AS added_at, b.*
            FROM user_shelf s
            JOIN books b ON b.id = s.book_id
            WHERE s.user_id = ?
            ORDER BY s.created_at DESC, s.id DESC
            """,
            (user_id,),
        ).fetchall()
        return [
            {
                "book_id": int(r["book_id"]),
                "source": r["source"],
                "added_at": r["added_at"] or "",
                "book": row_to_book_card(r, in_shelf=True),
            }
            for r in rows
        ]


def add_to_shelf(
    user_id: int,
    book_id: int,
    source: str = "manual",
    db_path: str | None = None,
) -> dict[str, Any]:
    if source not in ("seed", "manual", "agent"):
        raise ValueError(f"非法的书架来源类型: {source}")
    with _managed_conn(db_path) as conn:
        user_row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if user_row is None:
            raise LookupError(f"用户不存在: user_id={user_id}")
        book_row = conn.execute("SELECT id, title FROM books WHERE id = ?", (book_id,)).fetchone()
        if book_row is None:
            raise LookupError(f"图书不存在: book_id={book_id}")

        cur = conn.execute(
            "INSERT OR IGNORE INTO user_shelf (user_id, book_id, source) VALUES (?, ?, ?)",
            (user_id, book_id, source),
        )
        action = "added" if cur.rowcount > 0 else "already_exists"
        return {
            "action": action,
            "user_id": user_id,
            "book_id": book_id,
            "title": book_row["title"],
        }


def remove_from_shelf(
    user_id: int,
    book_id: int,
    db_path: str | None = None,
) -> dict[str, Any]:
    with _managed_conn(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM user_shelf WHERE user_id = ? AND book_id = ?",
            (user_id, book_id),
        )
        return {
            "deleted": cur.rowcount > 0,
            "user_id": user_id,
            "book_id": book_id,
        }


def add_search_history(user_id: int, query: str, db_path: str | None = None) -> None:
    clean_q = query.strip()
    if not clean_q:
        return
    with _managed_conn(db_path) as conn:
        user_row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if user_row is None:
            return
        conn.execute(
            "INSERT INTO search_history (user_id, query) VALUES (?, ?)",
            (user_id, clean_q),
        )


def get_recent_queries(
    user_id: int,
    limit: int = 5,
    db_path: str | None = None,
) -> list[str]:
    with _managed_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT query
            FROM search_history
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (user_id, max(limit * 4, 20)),
        ).fetchall()
    seen: set[str] = set()
    result: list[str] = []
    for r in rows:
        q = (r["query"] or "").strip()
        if q and q not in seen:
            seen.add(q)
            result.append(q)
            if len(result) >= limit:
                break
    return result


def build_user_profile(user_id: int, db_path: str | None = None) -> dict[str, Any] | None:
    with _managed_conn(db_path) as conn:
        user_row = conn.execute(
            "SELECT id, dataset_user_id, username, liked_tags FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if user_row is None:
            return None

        shelf_rows = conn.execute(
            """
            SELECT b.id, b.title, b.category
            FROM user_shelf s
            JOIN books b ON b.id = s.book_id
            WHERE s.user_id = ?
            ORDER BY s.created_at DESC, s.id DESC
            """,
            (user_id,),
        ).fetchall()

        shelf_book_ids = [int(r["id"]) for r in shelf_rows]
        shelf_titles = [r["title"] for r in shelf_rows]
        cat_counts = Counter(r["category"] for r in shelf_rows if r["category"])
        if cat_counts:
            top_categories = [cat for cat, _ in cat_counts.most_common(5)]
        else:
            raw_tags = user_row["liked_tags"] or ""
            top_categories = [t.strip() for t in raw_tags.split("|") if t.strip()][:5]

        query_rows = conn.execute(
            """
            SELECT query
            FROM search_history
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 20
            """,
            (user_id,),
        ).fetchall()

    seen: set[str] = set()
    recent_queries: list[str] = []
    for r in query_rows:
        q = (r["query"] or "").strip()
        if q and q not in seen:
            seen.add(q)
            recent_queries.append(q)
            if len(recent_queries) >= 5:
                break

    return {
        "user_id": int(user_row["id"]),
        "dataset_user_id": int(user_row["dataset_user_id"]) if user_row["dataset_user_id"] is not None else None,
        "username": user_row["username"],
        "shelf_book_ids": shelf_book_ids,
        "shelf_titles": shelf_titles,
        "top_categories": top_categories,
        "recent_queries": recent_queries,
    }


def _safe_parse_json(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        return {}


def get_chat_history(
    user_id: int,
    session_id: str | None = None,
    limit: int | None = None,
    db_path: str | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    with _managed_conn(db_path) as conn:
        resolved_session = (session_id or "").strip()
        if not resolved_session:
            latest = conn.execute(
                """
                SELECT session_id
                FROM chat_messages
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
            resolved_session = latest["session_id"] if latest else f"sess-user{user_id}-default"

        if limit is not None and limit > 0:
            rows = conn.execute(
                """
                SELECT id, role, content, metadata_json, created_at
                FROM (
                    SELECT id, role, content, metadata_json, created_at
                    FROM chat_messages
                    WHERE user_id = ? AND session_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                ) sub
                ORDER BY id ASC
                """,
                (user_id, resolved_session, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, role, content, metadata_json, created_at
                FROM chat_messages
                WHERE user_id = ? AND session_id = ?
                ORDER BY id ASC
                """,
                (user_id, resolved_session),
            ).fetchall()

    messages = [
        {
            "id": int(r["id"]),
            "role": r["role"],
            "content": r["content"],
            "metadata": _safe_parse_json(r["metadata_json"]),
            "created_at": r["created_at"] or "",
        }
        for r in rows
    ]
    return resolved_session, messages


def get_last_recommended_books(
    user_id: int,
    session_id: str,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    with _managed_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT metadata_json
            FROM chat_messages
            WHERE user_id = ? AND session_id = ? AND role = 'assistant'
            ORDER BY id DESC
            LIMIT 20
            """,
            (user_id, session_id),
        ).fetchall()

    for r in rows:
        meta = _safe_parse_json(r["metadata_json"])
        recs = meta.get("recommended_books")
        if isinstance(recs, list) and recs:
            result: list[dict[str, Any]] = []
            for idx, book in enumerate(recs, start=1):
                if isinstance(book, dict) and book.get("id") is not None:
                    result.append(
                        {
                            "index": int(book.get("index") or idx),
                            "id": int(book["id"]),
                            "title": str(book.get("title") or ""),
                        }
                    )
            if result:
                return result
    return []


def save_chat_message(
    user_id: int,
    session_id: str,
    role: str,
    content: str,
    metadata: dict[str, Any] | None = None,
    db_path: str | None = None,
) -> int:
    meta_str = json.dumps(metadata or {}, ensure_ascii=False)
    with _managed_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO chat_messages (user_id, session_id, role, content, metadata_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, session_id, role, content, meta_str),
        )
        return int(cur.lastrowid)
