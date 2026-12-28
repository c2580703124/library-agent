"""One-time migration of the original local MySQL catalog. Requires pre-filter archive."""
import csv
import io
import json
import zipfile
from datetime import datetime

from . import build_mysql as catalog
from . import import_ratings as ratings
from .content_recommend import read_pairs
from .import_ratings import check, TRAIN


def migrate():
    with zipfile.ZipFile(TRAIN.parent / "before_books_only.zip") as archive:
        old = [json.loads(line) for line in archive.open("data/intermediate/books_2036.jsonl")]
        source = io.TextIOWrapper(archive.open("data/intermediate/book_similarities.csv"), encoding="utf-8-sig")
        before = sorted((int(x["book_id"]), int(x["similar_book_id"]), float(x["similarity"]))
                        for x in csv.DictReader(source))
        history = io.TextIOWrapper(archive.open("data/recommend/ratings.csv"), encoding="utf-8-sig")
        mapping = {x["raw_id"]: x["id"] for x in old}
        removed = {x["id"] for x in old if x["source"]["item_type"] in ("periodical", "cd", "vcd")}
        old_votes = sorted((int(x["user_id"]), mapping[int(x["work_id"])], int(x["book_id"]),
                            int(x["star"]), x["date"], x["split"]) for x in csv.DictReader(history)
                           if mapping[int(x["work_id"])] in removed)
    new = catalog.load_books()
    pairs = sorted(read_pairs(new))
    check(len(removed) == 11 and len(old_votes) == 67 and
          set(mapping.values()) - removed == {x["id"] for x in new}, "Unexpected scope")
    placeholders = ",".join(["%s"] * len(removed))
    args = sorted(removed)
    db = ratings.connect()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT TABLE_NAME FROM information_schema.KEY_COLUMN_USAGE "
                        "WHERE REFERENCED_TABLE_SCHEMA=DATABASE() AND REFERENCED_TABLE_NAME "
                        "IN ('books','ratings','book_metadata','book_similarities')")
            check({x[0] for x in cur} <= {"ratings","book_metadata","book_similarities"}, "Additional references")
            backup = TRAIN.parent / datetime.now().strftime("mysql_before_%Y%m%d_%H%M%S.zip")
            with zipfile.ZipFile(backup, "x", zipfile.ZIP_DEFLATED) as z:
                for table in ("books","book_metadata","book_similarities","ratings","historical_users"):
                    cur.execute(f"SELECT * FROM {table} FOR UPDATE")
                    z.writestr(table + ".json", json.dumps([[x[0] for x in cur.description], cur.fetchall()],
                                                          ensure_ascii=False, default=str))
            with zipfile.ZipFile(backup) as z:
                check(z.testzip() is None, "Backup failed")
            catalog.verify(cur, old)
            cur.execute("SELECT book_id,similar_book_id,similarity FROM book_similarities ORDER BY 1,2")
            check(list(cur.fetchall()) == before, "Unexpected similarity data")
            cur.execute("SELECT user_id,book_id,source_book_id,star,CAST(rating_date AS CHAR),split "
                        f"FROM ratings WHERE book_id IN ({placeholders}) ORDER BY 1,2", args)
            check(list(cur.fetchall()) == old_votes, "Unexpected votes")
            check(cur.execute(f"DELETE FROM ratings WHERE book_id IN ({placeholders})", args) == 67, "Votes")
            check(cur.execute(f"DELETE FROM books WHERE id IN ({placeholders})", args) == 11, "Books")
            cur.executemany("UPDATE books SET weighted_score=%s WHERE id=%s",
                            [(x["weighted_score"], x["id"]) for x in new])
            users, votes = ratings.prepare(cur)
            affected = {x[0] for x in old_votes if x[-1] == "train"}
            cur.executemany("UPDATE historical_users SET train_count=%s,avg_star=%s,first_date=%s,"
                            "last_date=%s,liked_tags=%s WHERE user_id=%s",
                            [x[1:] + x[:1] for x in users if x[0] in affected])
            cur.execute("DELETE FROM book_similarities")
            cur.executemany("INSERT INTO book_similarities (book_id,similar_book_id,similarity) VALUES (%s,%s,%s)", pairs)
            cur.execute("SELECT book_id,similar_book_id,similarity FROM book_similarities ORDER BY 1,2")
            check(list(cur.fetchall()) == pairs, "Similarities differ")
            catalog.verify(cur, new)
            ratings.insert_or_check(cur, "historical_users", ratings.USER_COLS, "user_id", users)
            ratings.insert_or_check(cur, "ratings", ratings.RATING_COLS, "user_id,book_id", votes)
            with TRAIN.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.reader(f)
                next(reader)
                check(list(reader) == [list(map(str, row)) for row in ratings.training_rows(cur)], "Training mismatch")
            db.commit()
            print("MYSQL_OK", len(new), len(users), len(votes), len(pairs), backup)
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    migrate()
