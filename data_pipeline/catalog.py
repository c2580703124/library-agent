"""Read a small, immutable catalogue at service startup. No online Spark dependency."""
import csv
import json
import os
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", interpolate=False)
DEFAULT_DB = "data/library.db"
FIELDS = "id title author publisher publish_year rating rating_count weighted_score category tags summary cover_url".split()


def path_of(value):
    return ROOT / value


def location(db_path=DEFAULT_DB):
    if str(db_path) == DEFAULT_DB:
        source = os.getenv("DB_PATH", DEFAULT_DB)
        if source == DEFAULT_DB and os.getenv("MYSQL_USER") and os.getenv("MYSQL_PASSWORD"):
            return "mysql"
        return source
    return str(db_path)


def _read_db(db):
    with closing(db) as conn, closing(conn.cursor()) as cur:
        cur.execute("SELECT " + ",".join(FIELDS) + " FROM books ORDER BY id")
        rows = [dict(zip(FIELDS, r)) for r in cur.fetchall()]
        if isinstance(conn, sqlite3.Connection):
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='book_similarities'")
        else:
            cur.execute("SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema=DATABASE() AND table_name='book_similarities'")
        pairs = []
        if cur.fetchone():
            cur.execute("SELECT book_id,similar_book_id,similarity FROM book_similarities")
            pairs = cur.fetchall()
    return rows, pairs


def load_catalog(db_path=DEFAULT_DB):
    source = location(db_path)
    path = path_of(source)
    if source == "mysql":
        import pymysql
        if not os.getenv("MYSQL_PASSWORD") or not os.getenv("MYSQL_USER"):
            raise ValueError("Set MYSQL_USER and MYSQL_PASSWORD in the local .env for DB_PATH=mysql")
        rows, pairs = _read_db(pymysql.connect(
            host=os.getenv("MYSQL_HOST","127.0.0.1"), port=int(os.getenv("MYSQL_PORT","3306")),
            user=os.environ["MYSQL_USER"], password=os.environ["MYSQL_PASSWORD"],
            database=os.getenv("MYSQL_DATABASE","library_agent"), charset="utf8mb4",
            connect_timeout=5, read_timeout=10))
    elif source == "snapshot" or (source == DEFAULT_DB and not path.exists()):
        folder = ROOT / "data/intermediate"
        with (folder / "books_2025.jsonl").open(encoding="utf8") as f:
            rows = [{k: row[k] for k in FIELDS} for row in map(json.loads, f)]
        pairs = []
        if (folder / "book_similarities.csv").is_file():
            with (folder / "book_similarities.csv").open(encoding="utf-8-sig",newline="") as f:
                pairs = [(int(x["book_id"]),int(x["similar_book_id"]),float(x["similarity"]))
                         for x in csv.DictReader(f)]
    else:
        rows, pairs = _read_db(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True))
    books = {}
    for row in rows:
        bid = row["id"]
        if type(bid) is not int or bid in books:
            raise ValueError("Invalid or duplicate books.id")
        tags = row["tags"] or []
        if isinstance(tags,(str,bytes)):
            tags = json.loads(tags)
        if not isinstance(tags,list) or not all(isinstance(t,str) for t in tags):
            raise ValueError(f"Invalid tags for book {bid}")
        row["tags"] = list(dict.fromkeys(t.strip() for t in tags if t.strip()))
        row["publisher"] = row["publisher"] or ""
        for key in ("rating","weighted_score"):
            row[key] = float(row[key])
        books[bid] = row
    if not books:
        raise ValueError("Empty books table")
    neighbors = defaultdict(dict)
    for bid,other,value in pairs:
        if bid in books and other in books and bid!=other and 0<=float(value)<=1:
            neighbors[bid][other] = float(value)
    return books, dict(neighbors)
