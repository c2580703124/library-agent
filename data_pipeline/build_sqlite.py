"""Build the v2 delivery database atomically from the cleaned catalog and Spark exports."""
from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from data_pipeline.spark_als_pipeline import BOOK_CATEGORIES, CACHE, ROOT

SCHEMA = Path(__file__).with_name("schema_v2.sql")
COLUMNS = (
    "id", "representative_book_id", "title", "edition_title", "author", "publisher",
    "publish_year", "isbn", "version_count", "rating", "rating_count", "weighted_score",
    "category", "summary", "description_type", "cover_path", "cover_url", "source_url", "provider",
)
DEMO = (
    (865, "编程与投资读者", "偏爱编程技术、投资理财与经典名著（真实用户 #865）", ("Python 编程", "价值投资")),
    (1436, "推理悬疑迷", "钟爱推理悬疑、经典名著与武侠小说（真实用户 #1436）", ("东野圭吾", "密室推理")),
    (1262, "中国文学读者", "偏爱中国文学、经典名著与深度叙事（真实用户 #1262）", ("余华", "中国现当代文学")),
)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def book_rows(source, cache):
    scores = {int(r["work_id"]): r for r in rows(cache / "book_scores.csv")}
    books = []
    for work in rows(source / "works.csv"):
        if work["item_type"] != "book":
            continue
        book_id = int(work["work_id"])
        score = scores.pop(book_id)
        cover = Path(work["cover_path"])
        if cover.parts != ("covers", cover.name) or not (source / cover).is_file():
            raise ValueError(f"Missing or invalid cover for {book_id}")
        if work["primary_tag"] not in BOOK_CATEGORIES:
            raise ValueError(f"Unknown category for {book_id}")
        year = work["pub_year"]
        count = int(score["rating_count"])
        rating = float(work["avg_star"] or 0)
        weighted = float(score["weighted_score"])
        if (count != int(work["train_count"]) or not 0 <= rating <= 5
                or not 1 <= weighted <= 5
                or abs(rating - float(score["rating"])) > 0.00101):
            raise ValueError(f"Rating mismatch for {book_id}")
        books.append((
            book_id, int(work["representative_book_id"]), work["book_name"].strip(),
            work["edition_title"], work["author"].strip() or "未知作者", work["publisher"],
            int(year) if len(year) == 4 and year.isascii() and year.isdecimal() else None,
            work["isbn"], int(work["version_count"]), rating, count, weighted, work["primary_tag"],
            work["description"], work["description_type"], cover.as_posix(),
            work["cover_url"] or None, work["source_url"], work["provider"] or "NeoDB",
        ))
    if len(books) != 2025 or scores:
        raise ValueError("Book scores do not match the pure-book catalog")
    return books


def seed_users(db, users, history):
    now = datetime.now(timezone.utc).replace(microsecond=0)
    for app_id, (dataset_id, name, persona, queries) in enumerate(DEMO, 1):
        current = db.execute("SELECT dataset_user_id, username FROM users WHERE id=?", (app_id,)).fetchone()
        if current is not None:
            if current[0] != dataset_id:
                raise ValueError(f"Demo user ID already assigned: {app_id}")
            continue
        db.execute("INSERT INTO users(id,dataset_user_id,username,persona,liked_tags) VALUES(?,?,?,?,?)",
                   (app_id, dataset_id, name, persona, users[dataset_id]["liked_tags"]))
        recent = sorted(history[dataset_id], key=lambda r: (r["date"], -int(r["work_id"])), reverse=True)
        favorites = [r for r in recent if int(r["star"]) >= 4][:8]
        if len(favorites) != 8:
            raise ValueError(f"Not enough positive training ratings for {dataset_id}")
        db.executemany("INSERT INTO user_shelf(user_id,book_id,source,created_at) VALUES(?,?,'seed',?)",
                       [(app_id, int(r["work_id"]), r["date"]) for r in favorites])
        db.executemany("INSERT INTO search_history(user_id,query,created_at) VALUES(?,?,?)",
                       [(app_id, query, (now - timedelta(seconds=offset)).strftime("%Y-%m-%d %H:%M:%S"))
                        for offset, query in enumerate(queries)])


def build(source, target, cache=CACHE):
    books = book_rows(source, cache)
    ids = {r[0] for r in books}
    users = {int(r["user_id"]): r for r in rows(source / "users.csv")}
    history = defaultdict(list)
    for row in rows(source / "ratings.csv"):
        if row["split"] == "train" and int(row["work_id"]) in ids:
            history[int(row["user_id"])].append(row)
    seen = {uid: {int(r["work_id"]) for r in events} for uid, events in history.items()}
    reviews = [(int(r["work_id"]), int(r["star"]), int(r["vote_count"]), r["date"], r["comment"])
               for r in rows(source / "reviews.csv") if int(r["work_id"]) in ids]
    neighbors = [(int(r["book_id"]), int(r["similar_book_id"]), float(r["similarity"]))
                 for r in rows(cache / "book_similarities.csv")]
    recommendations = [(int(r["dataset_user_id"]), int(r["book_id"]), float(r["predicted_star"]),
                        int(r["rank_pos"])) for r in rows(cache / "als_recommendations.csv")]
    if (Counter(a for a, _, _ in neighbors) != Counter({i: 6 for i in ids})
            or any(a == b or b not in ids or not 0 <= s <= 1 for a,b,s in neighbors)):
        raise ValueError("Invalid book similarity data")
    ranks = defaultdict(set)
    for uid, bid, star, rank in recommendations:
        if uid not in users or bid not in ids or not 1 <= star <= 5 or bid in seen[uid]:
            raise ValueError("Invalid ALS recommendation")
        ranks[uid].add(rank)
    if (len(recommendations) != 30 * len(seen) or set(ranks) != set(seen)
            or any(value != set(range(1, 31)) for value in ranks.values())):
        raise ValueError("Missing ALS Top-30 recommendations")

    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as folder:
        temporary = Path(folder) / target.name
        db = sqlite3.connect(temporary)
        try:
            # An existing serving database may contain user data. Use a separate build path.
            if target.exists():
                raise FileExistsError(f"{target} already exists. Choose a separate --output path.")
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(SCHEMA.read_text(encoding="utf8"))
            with db:
                placeholders = ",".join("?" for _ in COLUMNS)
                db.executemany(f"INSERT INTO books({','.join(COLUMNS)}) VALUES({placeholders})", books)
                db.executemany("INSERT INTO book_reviews(book_id,star,vote_count,review_date,comment) VALUES(?,?,?,?,?)",
                               reviews)
                db.executemany("INSERT INTO book_similarities VALUES(?,?,?)", neighbors)
                db.executemany("INSERT INTO als_recommendations VALUES(?,?,?,?)", recommendations)
                seed_users(db, users, history)
                if (db.execute("PRAGMA foreign_key_check").fetchone() or
                        db.execute("PRAGMA quick_check").fetchone() != ("ok",)):
                    raise ValueError("SQLite integrity checks failed")
        finally:
            db.close()
        # Link refuses to overwrite a database created by another process during the build.
        if os.name == "nt":
            temporary.rename(target)
        else:
            os.link(temporary, target)
    print(f"SQLITE_OK {target} books={len(books)} reviews={len(reviews)} "
          f"similarities={len(neighbors)} recommendations={len(recommendations)}")


def main():
    load_dotenv(ROOT / ".env", interpolate=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / os.getenv("DB_PATH", "data/library.db"))
    args = parser.parse_args()
    source = ROOT / os.getenv("RECOMMEND_DATA_DIR", "data/recommend")
    build(source, args.output)


if __name__ == "__main__":
    main()
