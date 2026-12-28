"""python -m data_pipeline.import_ratings
Load historical readers and ratings. Export only verified training rows for Spark.
"""
import csv
import getpass
import os
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TRAIN = DATA / "intermediate/profile_train.csv"
USER_COLS = "user_id,train_count,avg_star,first_date,last_date,liked_tags"
RATING_COLS = "user_id,book_id,source_book_id,star,rating_date,split"
USER_SQL = """
CREATE TABLE IF NOT EXISTS historical_users (
    user_id INT PRIMARY KEY,
    train_count INT UNSIGNED NOT NULL,
    avg_star DECIMAL(5,3) NOT NULL,
    first_date DATE NOT NULL,
    last_date DATE NOT NULL,
    liked_tags VARCHAR(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""
RATING_SQL = """
CREATE TABLE IF NOT EXISTS ratings (
    user_id INT NOT NULL,
    book_id INT NOT NULL COMMENT 'books.id, not the edition ID in ratings.csv',
    source_book_id INT NOT NULL COMMENT 'original edition ID in data/recommend/books.csv',
    star TINYINT UNSIGNED NOT NULL CHECK (star BETWEEN 1 AND 5),
    rating_date DATE NOT NULL,
    split ENUM('train','test') NOT NULL,
    PRIMARY KEY(user_id,book_id),
    INDEX idx_book_split(book_id,split),
    INDEX idx_split_user_date(split,user_id,rating_date),
    FOREIGN KEY(user_id) REFERENCES historical_users(user_id),
    FOREIGN KEY(book_id) REFERENCES books(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"""


def check(ok, message):
    if not ok:
        raise ValueError(message)


def connect():
    load_dotenv(ROOT / ".env", interpolate=False)
    password = os.getenv("MYSQL_PASSWORD")
    if password is None:
        password = getpass.getpass("Local MySQL password: ")
    return pymysql.connect(host="127.0.0.1", port=3306, user=os.getenv("MYSQL_USER", "root"),
                           password=password, database="library_agent", charset="utf8mb4",
                           connect_timeout=6, autocommit=False)


def read(name):
    with (DATA / "recommend" / name).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def prepare(cur):
    cur.execute("SELECT raw_id,id,title,rating_count FROM books")
    catalog = {wid: (bid, title, n) for wid, bid, title, n in cur}
    works = {int(x["work_id"]): x["book_name"] for x in read("works.csv")}
    check(len(works) == 2025 and {k:v[1] for k,v in catalog.items()} == works,
          "MySQL and works.csv differ")
    editions = {int(x["book_id"]): int(x["work_id"]) for x in read("books.csv")}
    users = sorted((int(x["user_id"]), int(x["train_count"]), Decimal(x["avg_star"]),
                    date.fromisoformat(x["first_date"]), date.fromisoformat(x["last_date"]),
                    x["liked_tags"]) for x in read("users.csv"))
    ids = {x[0] for x in users}
    check(len(users) == len(ids) == 5000, "Invalid user IDs")
    ratings, seen = [], set()
    train, test, votes = defaultdict(list), defaultdict(list), Counter()
    for x in read("ratings.csv"):
        uid, wid, old, star = (int(x[k]) for k in ("user_id","work_id","book_id","star"))
        day, split = date.fromisoformat(x["date"]), x["split"]
        check(uid in ids and editions.get(old) == wid and 1 <= star <= 5
              and split in ("train","test") and (uid,wid) not in seen, f"Invalid rating {uid}/{wid}")
        seen.add((uid,wid))
        ratings.append((uid, catalog[wid][0], old, star, day, split))
        if split == "train":
            train[uid].append((day, star))
            votes[wid] += 1
        else:
            test[uid].append(day)
    check(len(ratings) == 122473 and sum(votes.values()) == 115803, "Count mismatch")
    check(all(votes[k] == v[2] for k,v in catalog.items()), "Book rating count mismatch")
    for uid, count, avg, start, end, _ in users:
        days, scores = zip(*train[uid])
        check((count,start,end) == (len(scores),min(days),max(days))
              and abs(avg - Decimal(sum(scores))/count) <= Decimal("0.00050001")
              and (not test[uid] or min(test[uid]) > end), f"User split mismatch {uid}")
    return users, sorted(ratings)


def insert_or_check(cur, table, cols, order, rows):
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    size = cur.fetchone()[0]
    check(size in (0,len(rows)), f"Existing {table} has different rows. No overwrite.")
    if not size:
        sql = f"INSERT INTO {table} ({cols}) VALUES (" + ",".join(["%s"]*len(rows[0])) + ")"
        for start in range(0,len(rows),2000):
            cur.executemany(sql, rows[start:start+2000])
    cur.execute(f"SELECT {cols} FROM {table} ORDER BY {order}")
    check(list(cur.fetchall()) == rows, f"Failed full comparison of {table}")
    print(table, len(rows), "verified" if size else "inserted", flush=True)


def training_rows(cur):
    cur.execute("""SELECT r.user_id,r.book_id,r.star,r.rating_date,b.category,b.author,
                   JSON_UNQUOTE(JSON_EXTRACT(m.source_record,'$.primary_tag')) AS topic
                   FROM ratings r JOIN books b ON r.book_id=b.id
                   JOIN book_metadata m ON b.id=m.book_id
                   WHERE r.split='train' ORDER BY r.user_id,r.book_id""")
    rows = cur.fetchall()
    check(len(rows)==115803 and all(x[4] and x[6] for x in rows), "Incomplete training join")
    return rows


def main():
    db = connect()
    try:
        with db.cursor() as cur:
            users, ratings = prepare(cur)
            cur.execute(USER_SQL)
            cur.execute(RATING_SQL)
            cur.execute("""SELECT engine FROM information_schema.tables WHERE table_schema=DATABASE()
                           AND table_name IN ('historical_users','ratings')""")
            check([x[0] for x in cur] == ["InnoDB","InnoDB"], "InnoDB required")
            insert_or_check(cur,"historical_users",USER_COLS,"user_id",users)
            insert_or_check(cur,"ratings",RATING_COLS,"user_id,book_id",ratings)
            rows = training_rows(cur)
            TRAIN.parent.mkdir(exist_ok=True, parents=True)
            tmp = TRAIN.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f,lineterminator="\n")
                writer.writerow("user_id book_id star rating_date category author topic".split())
                writer.writerows(rows)
            db.commit()
            tmp.replace(TRAIN)
            print("TRAIN_EXPORT_OK",len(rows),TRAIN)
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
