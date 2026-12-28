"""Load the verified Spark output into local MySQL 8. No destructive refresh."""
import csv
import getpass
import json
import os
import sys
from pathlib import Path

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shared.constants import BOOK_CATEGORIES

DATA = ROOT / "data"
FIELDS = ("id", "raw_id", "title", "author", "publisher", "publish_year", "price",
          "rating", "rating_count", "weighted_score", "category", "tags", "summary", "cover_url")
COLS = ",".join(FIELDS)
DDL = """
CREATE TABLE IF NOT EXISTS books (
    id INT PRIMARY KEY,
    raw_id INT NOT NULL UNIQUE COMMENT 'data/recommend/works.csv work_id',
    title VARCHAR(255) NOT NULL,
    author VARCHAR(255) NOT NULL,
    publisher VARCHAR(255) NOT NULL,
    publish_year INT NULL,
    price VARCHAR(64) NOT NULL DEFAULT '',
    rating DECIMAL(3,1) NOT NULL COMMENT 'train mean x 2; 0 if unrated',
    rating_count INT UNSIGNED NOT NULL,
    weighted_score DECIMAL(6,4) NOT NULL,
    category VARCHAR(32) NOT NULL,
    tags JSON NOT NULL,
    summary TEXT NOT NULL,
    cover_url TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_category(category), INDEX idx_weighted(weighted_score DESC),
    INDEX idx_rating(rating DESC), INDEX idx_votes(rating_count DESC),
    INDEX idx_title(title), INDEX idx_author(author)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""
DETAIL = """
CREATE TABLE IF NOT EXISTS book_metadata (
    book_id INT PRIMARY KEY,
    isbn CHAR(13),
    cover_path VARCHAR(255) NOT NULL,
    source_url TEXT NOT NULL,
    source_record JSON NOT NULL,
    INDEX idx_isbn(isbn),
    FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_books(base=False):
    path = DATA / "intermediate" / ("etl_2025.jsonl" if base else "books_2025.jsonl")
    with path.open(encoding="utf8") as f:
        rows = [json.loads(line) for line in f]
    with (DATA / "recommend/works.csv").open(encoding="utf-8-sig", newline="") as f:
        original = {int(x["work_id"]): x for x in csv.DictReader(f)}
    require(len(rows) == len(original) == 2025, "Unexpected catalog size")
    with (DATA / "recommend/book_id_map.csv").open(encoding="utf-8-sig") as f:
        pairs = [(int(x["work_id"]), int(x["book_id"])) for x in csv.DictReader(f)]
    require([(x["raw_id"], x["id"]) for x in rows] == pairs and
            len(set(x["id"] for x in rows)) == len(rows) and
            all(x["source"]["item_type"] == "book" for x in rows), "Invalid book map")
    require([x["raw_id"] for x in rows] == sorted(original), "Unexpected works")
    require({x["category"] for x in rows} == set(BOOK_CATEGORIES), "Invalid categories")
    require(sum(x["rating_count"] for x in rows) == 115803, "Unexpected rating count")
    for x in rows:
        src = x["source"]
        require({k: "" if v is None else str(v) for k,v in src.items()} == original[x["raw_id"]],
                f"Stale data at {x['raw_id']}, rerun Spark")
        require((DATA / "recommend" / src["cover_path"]).is_file(), "Missing cover")
        if x.get("model") in ("deepseek-flash","local"):
            require(not base and 50 <= len(x["summary"]) <= 80 and
                    3 <= len(set(x["tags"])) == len(x["tags"]) <= 5, "Invalid enrichment")
        else:
            require(x["summary"] == src["description"], "Original summary mismatch")
        require(x["title"] == src["book_name"].strip()
                and x["rating_count"] == int(src["train_count"]) and 0 <= x["rating"] <= 10
                and 0 <= x["weighted_score"] <= 10, "Invalid transformed record")
    return rows


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def verify(cur, rows):
    cur.execute(f"SELECT {COLS} FROM books ORDER BY id")
    result = cur.fetchall()
    require(len(result) == len(rows), "Existing catalog differs; no overwrite")
    for expected, record in zip(rows, result):
        actual = dict(zip(FIELDS, record))
        actual["tags"] = json.loads(actual["tags"])
        for key in ("rating", "weighted_score"):
            actual[key] = float(actual[key])
        require(all(actual[k] == expected[k] for k in FIELDS),
                f"Different book id {expected['id']}; no overwrite")
    cur.execute("SELECT book_id,isbn,cover_path,source_url,source_record FROM book_metadata ORDER BY book_id")
    details = cur.fetchall()
    require(len(details) == len(rows), "Metadata count mismatch")
    for x, (bid, isbn, path, url, obj) in zip(rows, details):
        src = x["source"]
        require((bid, isbn, path, url, json.loads(obj)) ==
                (x["id"], src["isbn"], src["cover_path"], src["source_url"], src),
                f"Metadata mismatch for {bid}")


def main():
    rows = load_books()
    load_dotenv(ROOT / ".env", interpolate=False)
    password = os.getenv("MYSQL_PASSWORD")
    if password is None:
        password = getpass.getpass("Local MySQL password: ")
    db = pymysql.connect(host="127.0.0.1", port=3306, user=os.getenv("MYSQL_USER","root"),
                         password=password, charset="utf8mb4", autocommit=False, connect_timeout=6)
    try:
        with db.cursor() as cur:
            cur.execute("CREATE DATABASE IF NOT EXISTS library_agent CHARACTER SET utf8mb4")
            cur.execute("USE library_agent")
            cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=DATABASE()")
            names = {x[0].lower() for x in cur.fetchall()}
            if "books" in names and "book_metadata" not in names:
                cur.execute("SELECT 1 FROM books LIMIT 1")
                require(not cur.fetchone(), "Found an existing separate catalog; stopping")
            cur.execute(DDL)
            cur.execute(DETAIL)
            cur.execute("SELECT ENGINE FROM information_schema.tables WHERE table_schema=DATABASE() "
                        "AND table_name IN ('books','book_metadata')")
            require([x[0] for x in cur.fetchall()] == ["InnoDB","InnoDB"], "InnoDB required")
            cur.execute("SELECT COUNT(*) FROM books")
            fresh = cur.fetchone()[0] == 0
            if fresh:
                marks = ",".join(["%s"] * len(FIELDS))
                cur.executemany(f"INSERT INTO books ({COLS}) VALUES ({marks})",
                                [tuple(encode(x[k]) if k=="tags" else x[k] for k in FIELDS) for x in rows])
                cur.executemany("INSERT INTO book_metadata "
                                "(book_id,isbn,cover_path,source_url,source_record) VALUES (%s,%s,%s,%s,%s)",
                                [(x["id"], x["source"]["isbn"], x["source"]["cover_path"],
                                  x["source"]["source_url"], encode(x["source"])) for x in rows])
            verify(cur, rows)
            db.commit()
            verify(cur, rows)
            cur.execute("SELECT COUNT(*),COUNT(DISTINCT raw_id),COUNT(DISTINCT category),"
                        "SUM(rating_count),SUM(rating_count=0),COUNT(isbn) "
                        "FROM books b JOIN book_metadata m ON b.id=m.book_id")
            print("MYSQL_OK", "inserted" if fresh else "already present", cur.fetchone())
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
