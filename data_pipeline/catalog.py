"""Read the v2 SQLite catalog using the same work IDs as the online backend."""
import os
from contextlib import closing
from pathlib import Path, PurePosixPath
import sqlite3

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = "data/library.db"
load_dotenv(ROOT / ".env", interpolate=False)
FIELDS = (
    "id", "title", "author", "publisher", "publish_year", "isbn", "rating",
    "rating_count", "weighted_score", "category", "summary", "source_url", "cover_path",
)


def path_of(value):
    return ROOT / value


def database_path(db_path=DEFAULT_DB):
    source = os.getenv("DB_PATH", DEFAULT_DB) if str(db_path) == DEFAULT_DB else db_path
    return path_of(source)


def load_catalog(db_path=DEFAULT_DB):
    """Return public book fields and whether the offline ALS table has data."""
    uri = database_path(db_path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        books = {}
        for row in db.execute(f"SELECT {','.join(FIELDS)} FROM books ORDER BY id"):
            book = dict(row)
            cover = PurePosixPath(book.pop("cover_path") or "").name
            book["cover_url"] = f"/covers/{cover}" if cover else None
            books[book["id"]] = book
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='als_recommendations'").fetchone()
        als_available = bool(exists and db.execute("SELECT 1 FROM als_recommendations LIMIT 1").fetchone())
    if not books:
        raise ValueError("SQLite catalog is empty")
    return books, als_available


def load_als(path, dataset_user_id):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return dict(db.execute(
            "SELECT book_id,predicted_star FROM als_recommendations WHERE dataset_user_id=?",
            (dataset_user_id,),
        ))


def search_candidate_ids(path, category, author, min_rating):
    """Apply v2 hard filters in SQLite before either ranking path."""
    clauses, values = [], []
    if category:
        clauses.append("category = ?")
        values.append(category)
    if author:
        clauses.append("author LIKE ? ESCAPE '!'")
        # Treat author names as user text, including literal wildcard characters.
        pattern = author.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        values.append(f"%{pattern}%")
    if min_rating is not None:
        clauses.append("rating >= ?")
        values.append(min_rating)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return [book_id for book_id, in db.execute(f"SELECT id FROM books{where}", values)]
