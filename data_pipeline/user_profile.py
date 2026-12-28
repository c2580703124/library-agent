"""spark-submit data_pipeline/user_profile.py
Verify against MySQL: python -m data_pipeline.user_profile --verify-db
"""
import argparse
import csv
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data_pipeline.import_ratings import TRAIN, check, connect, training_rows

OUT = TRAIN.parent / "user_profiles.jsonl"
FIELDS = "user_id train_count avg_star first_date last_date active_days liked_count liked_ratio favorite_categories favorite_tags favorite_authors recent_ratings".split()
JSON_FIELDS = FIELDS[8:]


def build(spark):
    from pyspark.sql import functions as F, Window
    source_hash = hashlib.sha256(TRAIN.read_bytes()).hexdigest()
    data = (spark.read.options(header=True,escape='"',mode="FAILFAST")
            .schema("user_id INT, book_id INT, star INT, rating_date DATE, category STRING, author STRING, topic STRING")
            .csv(TRAIN.as_posix()).cache())
    check(data.count()==data.dropna().count()==data.select("user_id","book_id").distinct().count()==115803,
          "Bad training snapshot")
    base = data.groupBy("user_id").agg(
        F.count("*").alias("train_count"), F.round(F.avg("star"),3).alias("avg_star"),
        F.min("rating_date").alias("first_date"), F.max("rating_date").alias("last_date"),
        F.countDistinct("rating_date").alias("active_days"),
        F.sum((F.col("star")>=4).cast("int")).alias("liked_count")
    ).withColumn("liked_ratio",F.round(F.col("liked_count")/F.col("train_count"),6))
    # A single credited lead author per edition avoids crediting translators as co-authors.
    lead = F.trim(F.regexp_replace(F.split("author",r"\s+/\s+")[0],
                                   r"^(\[[^\]]{1,12}\]|【[^】]{1,12}】|（[^）]{1,12}）|\([^)]{1,12}\))\s*", ""))
    liked = (data.filter("star>=4")
             .withColumn("lead", F.regexp_replace(lead, r"^幾米$", "几米"))
             .withColumn("lead", F.when(F.col("lead").isin("たかぎなおこ","高木直子 图","高木直子 图文"),
                                        "高木直子").otherwise(F.col("lead"))).cache())

    tags = spark.read.json((TRAIN.parent/"books_2025.jsonl").as_posix()).select(
        F.col("id").alias("book_id"), F.explode("tags").alias("tag"))
    def preferences(col, field, limit):
        source = liked.join(tags,"book_id") if col=="tag" else liked
        freq = (source.where(~F.col(col).isin("", "未知作者"))
                .groupBy("user_id", F.col(col).alias("name"))
                .agg(F.count("*").alias("votes"), F.sum("star").alias("points")))
        rank = Window.partitionBy("user_id").orderBy(F.desc("votes"),F.desc("points"),"name")
        ranked = freq.withColumn("pos",F.row_number().over(rank)).filter(F.col("pos") <= limit)
        return ranked.groupBy("user_id").agg(F.to_json(F.sort_array(F.collect_list(
            F.struct("pos","name","votes","points")))).alias(field))

    latest = Window.partitionBy("user_id").orderBy(F.desc("rating_date"),"book_id")
    recent = (data.withColumn("pos", F.row_number().over(latest)).filter("pos<=5")
              .groupBy("user_id").agg(F.to_json(F.sort_array(F.collect_list(
                  F.struct("pos","book_id","star","rating_date","topic")))).alias("recent_ratings")))
    result = base.join(recent,"user_id")
    for col, field in zip(["category","tag","lead"],JSON_FIELDS[:3]):
        result = result.join(preferences(col,field,3), "user_id","left")
    result = result.fillna("[]",subset=JSON_FIELDS).select(*FIELDS).orderBy("user_id")
    rows = result.toPandas().to_dict("records")
    check(len(rows)==5000 and sum(r["train_count"] for r in rows)==115803, "Profile totals differ")
    check(hashlib.sha256(TRAIN.read_bytes()).hexdigest()==source_hash, "Training data changed")
    tmp = OUT.with_suffix(".tmp")
    with tmp.open("w",encoding="utf8",newline="\n") as f:
        for row in rows:
            for key in JSON_FIELDS:
                row[key] = json.loads(row[key])
            for key in ["first_date","last_date"]:
                row[key] = row[key].isoformat()
            f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n")
    tmp.replace(OUT)
    with OUT.with_name("user_profiles_preview.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=FIELDS[:-1],extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row, **{field:" | ".join(f"{t['name']} ({t['votes']})" for t in row[field])
                                           for field in JSON_FIELDS[:3]}))
    print("SPARK_PROFILES_OK",len(rows),sum(x["liked_count"]==0 for x in rows),"without likes", OUT)


def verify_db():
    from collections import Counter,defaultdict
    with OUT.open(encoding="utf8") as f:
        profiles = [json.loads(line) for line in f]
    check(len(profiles)==5000, "Missing profiles")
    db = connect()
    try:
        with db.cursor() as cur:
            cur.execute("START TRANSACTION READ ONLY")
            cur.execute("SELECT user_id,train_count,avg_star FROM historical_users ORDER BY user_id")
            users = cur.fetchall()
            check(len(users)==len(profiles), "Missing historical users")
            for (uid,n,avg), profile in zip(users, profiles):
                check((uid,n)==(profile["user_id"],profile["train_count"]) and abs(float(avg)-profile["avg_star"])<0.00101, "User mismatch")
            cur.execute("SELECT split,COUNT(*) FROM ratings GROUP BY split")
            check(dict(cur.fetchall())=={"train":115803,"test":6670},"Split mismatch")
            history = defaultdict(list)
            with TRAIN.open(encoding="utf8",newline="") as f:
                reader = csv.reader(f)
                next(reader)
                for event, csv_row in zip(training_rows(cur), reader, strict=True):
                    check(list(map(str,event))==csv_row, "Training export is stale")
                    history[event[0]].append(event)
            check(sorted(history)==[x["user_id"] for x in profiles], "User mismatch")
            cur.execute("SELECT id,tags FROM books")
            tags = {bid:json.loads(value) for bid,value in cur}
            for p in profiles:
                events = history[p["user_id"]]
                days = {x[3] for x in events}
                liked = [x for x in events if x[2]>=4]
                check(p["train_count"]==len(events) and p["liked_count"]==len(liked)
                      and p["active_days"]==len(days) and p["first_date"]==str(min(days))
                      and p["last_date"]==str(max(days))
                      and abs(p["avg_star"]-sum(x[2] for x in events)/len(events))<=0.00050001
                      and abs(p["liked_ratio"]-len(liked)/len(events))<=0.000000501,
                      "Profile mismatch")
                for field,col in (("favorite_categories",4),("favorite_tags",6)):
                    votes = Counter()
                    points = Counter()
                    for x in liked:
                        for name in (tags[x[1]] if field=="favorite_tags" else [x[col]]):
                            votes[name] += 1
                            points[name] += x[2]
                    top = sorted(votes,key=lambda k:(-votes[k],-points[k],k))[:3]
                    check(p[field]==[dict(pos=j,name=k,votes=votes[k],points=points[k])
                                     for j,k in enumerate(top,1)],"Preference mismatch")
                recent = sorted(events,key=lambda x:(-x[3].toordinal(),x[1]))[:5]
                check(p["recent_ratings"]==[dict(pos=j,book_id=x[1],star=x[2],
                      rating_date=str(x[3]),topic=x[6]) for j,x in enumerate(recent,1)],"Recent mismatch")
            print("MYSQL_PROFILE_CHECK_OK", len(history), "liked",sum(x["liked_count"] for x in profiles))
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-db",action="store_true", help="Read-only MySQL cross-check")
    if parser.parse_args().verify_db:
        verify_db()
    else:
        os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
        from pyspark.sql import SparkSession
        session = (SparkSession.builder.appName("ReaderProfiles")
                   .config("spark.ui.enabled","false").config("spark.sql.shuffle.partitions","8")
                   .getOrCreate())
        session.sparkContext.setLogLevel("ERROR")
        try:
            build(session)
        finally:
            session.stop()
