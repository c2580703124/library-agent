"""Train explicit-feedback ALS and export the v2 SQLite inputs."""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.constants import BOOK_CATEGORIES

CACHE = ROOT / "data/intermediate/v2"
M = 20
PARAMS = {"rank": 16, "maxIter": 10, "regParam": 0.1}
BUCKETS = ("4.5-5.0", "4.0-4.4", "3.5-3.9", "3.0-3.4", "<3.0")


def write_csv(path, columns, rows):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)
    temporary.replace(path)


def export_als(train, test, catalog):
    from pyspark.ml.evaluation import RegressionEvaluator
    from pyspark.ml.recommendation import ALS

    model = ALS(userCol="user_id", itemCol="work_id", ratingCol="star", seed=42,
                coldStartStrategy="drop", nonnegative=True, **PARAMS).fit(train)
    predicted = model.transform(test).cache()
    count = predicted.count()
    metrics = dict(rank=PARAMS["rank"], max_iter=PARAMS["maxIter"],
                   reg_param=PARAMS["regParam"], cold_start_strategy="drop",
                   evaluated_test_rows=count)
    for metric in ("rmse", "mae"):
        metrics[metric] = RegressionEvaluator(
            labelCol="star", predictionCol="prediction", metricName=metric).evaluate(predicted)
    predicted.unpersist()

    users = model.userFactors.orderBy("id").toPandas()
    items = model.itemFactors.orderBy("id").toPandas()
    user_ids = users["id"].tolist()
    work_ids = items["id"].tolist()
    user_factors = np.stack(users["features"]).astype(np.float32)
    item_factors = np.stack(items["features"]).astype(np.float32)
    position = {work_id: index for index, work_id in enumerate(work_ids)}
    seen = train.groupBy("user_id").agg({"work_id": "collect_set"}).toPandas()
    history = dict(zip(seen["user_id"], seen.iloc[:, 1]))
    all_scores = user_factors @ item_factors.T
    recommendations = []
    for user, scores in zip(user_ids, all_scores):
        scores[[position[work_id] for work_id in history[user]]] = -np.inf
        picks = np.argsort(-scores, kind="stable")[:30]
        if not np.isfinite(scores[picks]).all() or len(picks) != 30:
            raise ValueError(f"Too few unseen candidates for {user}")
        recommendations.extend((user, work_ids[index], round(float(np.clip(scores[index], 1, 5)), 4), rank)
                               for rank, index in enumerate(picks, 1))
    write_csv(CACHE / "als_recommendations.csv",
              ("dataset_user_id", "book_id", "predicted_star", "rank_pos"), recommendations)

    norms = np.linalg.norm(item_factors, axis=1)
    normalized = item_factors / np.maximum(norms[:, None], 1e-8)
    similarity = np.clip(normalized @ normalized.T, 0, 1)
    np.fill_diagonal(similarity, -np.inf)
    # Unrated works have no ALS item factor. Fill their lists with same-category books
    # by Bayesian score and store 0, meaning no measured ALS cosine.
    ranked = catalog.sort_values(["weighted_score", "rating_count", "work_id"], ascending=[False, False, True])
    popular = ranked["work_id"].tolist()
    by_category = ranked.groupby("category", sort=False)["work_id"].agg(list).to_dict()
    edges = []
    for row in catalog.itertuples(index=False):
        index = position.get(row.work_id)
        if index is not None and norms[index] > 1e-8:
            neighbors = np.argsort(-similarity[index], kind="stable")[:6]
            edges.extend((row.work_id, work_ids[j], round(float(similarity[index, j]), 4)) for j in neighbors)
        else:
            candidates = dict.fromkeys(by_category[row.category] + popular)
            candidates.pop(row.work_id, None)
            edges.extend((row.work_id, other, 0.0) for other in list(candidates)[:6])
    write_csv(CACHE / "book_similarities.csv", ("book_id", "similar_book_id", "similarity"), edges)
    print("ALS_OK", len(user_ids), len(work_ids), len(edges), len(recommendations), metrics, flush=True)
    return metrics


def run(spark, source, analytics):
    from pyspark.sql import functions as F

    def read(name):
        return spark.read.options(header=True, escape='"', mode="FAILFAST").csv(
            (source / f"{name}.csv").as_posix()
        )

    raw = read("works")
    total = raw.count()
    works = (raw.filter(F.col("item_type") == "book").select(
        F.col("work_id").cast("int").alias("work_id"),
        F.col("primary_tag").alias("category"),
        F.coalesce("author", F.lit("未知作者")).alias("author"),
        F.col("pub_year").cast("int").alias("year"),
        F.col("train_count").cast("int").alias("source_count"),
    ).cache())
    count = works.count()
    if count != 2025 or works.select("work_id").distinct().count() != count:
        raise ValueError("Expected 2,025 distinct pure books")
    ids = works.select("work_id")
    ratings = (read("ratings").selectExpr("int(user_id) user_id", "int(work_id) work_id",
                                        "float(star) star", "split")
               .join(ids, "work_id").cache())
    if ratings.filter("star is null OR star < 1 OR star > 5 OR user_id is null "
                      "OR split is null OR split NOT IN ('train','test')").take(1):
        raise ValueError("Invalid rating")
    if ratings.count() != ratings.select("user_id", "work_id").distinct().count():
        raise ValueError("Duplicate rating or train/test overlap")
    train, test = (ratings.filter(F.col("split") == split).select("user_id", "work_id", "star")
                   for split in ("train", "test"))
    ntrain, ntest = train.count(), test.count()
    if not ntrain or not ntest:
        raise ValueError("Empty training or test set")
    mean = train.agg(F.avg("star")).first()[0]
    stats = train.groupBy("work_id").agg(F.count("*").alias("rating_count"), F.sum("star").alias("points"))
    books = (works.join(stats, "work_id", "left").fillna(0, ["rating_count", "points"])
             .withColumn("rating", F.when(F.col("rating_count") > 0,
                                          F.round(F.col("points") / F.col("rating_count"), 3)).otherwise(0.0))
             .withColumn("weighted_score",
                         F.round((F.col("points") + M * mean) / (F.col("rating_count") + M), 4)).cache())
    if books.filter("source_count is null OR source_count != rating_count").take(1):
        raise ValueError("Training counts disagree with works.csv")
    catalog = books.orderBy("work_id").toPandas()
    if not set(catalog["category"]).issubset(BOOK_CATEGORIES):
        raise ValueError("Unexpected primary_tag")
    write_csv(CACHE / "book_scores.csv", ("work_id", "rating", "rating_count", "weighted_score"),
              catalog[["work_id", "rating", "rating_count", "weighted_score"]].itertuples(index=False, name=None))

    def records(frame):
        return json.loads(frame.toPandas().to_json(orient="records", force_ascii=False))

    categories = records(books.groupBy("category").agg(
        F.count("*").alias("count"),
        F.round(F.avg(F.when(F.col("rating_count") > 0, F.col("rating"))), 2).alias("avg_rating"),
        F.round(F.avg("weighted_score"), 2).alias("avg_weighted_score"),
    ).orderBy(F.desc("count"), "category"))
    present = {row["category"] for row in categories}
    categories.extend(dict(category=category, count=0, avg_rating=0.0, avg_weighted_score=0.0)
                      for category in BOOK_CATEGORIES if category not in present)
    bucket = F.lit(BUCKETS[-1])
    for cutoff, label in reversed(tuple(zip((4.5, 4.0, 3.5, 3.0), BUCKETS))):
        bucket = F.when(F.col("rating") >= cutoff, label).otherwise(bucket)
    distribution = {row["bucket"]: row["count"] for row in books.filter("rating_count>0")
                    .groupBy(bucket.alias("bucket")).count().collect()}
    authors = records(books.filter("author != '未知作者'").groupBy("author").agg(
        F.count("*").alias("book_count"),
        F.round(F.avg(F.when(F.col("rating_count") > 0, F.col("rating"))), 2).alias("avg_rating"),
    ).orderBy(F.desc("book_count"), "author").limit(20))
    years = records(books.filter("year is not null").groupBy(
        F.concat((F.floor(F.col("year") / 10) * 10).cast("string"), F.lit("s")).alias("decade")
    ).count().orderBy("decade"))
    metrics = export_als(train, test, catalog)
    output = dict(generated_at=datetime.now().isoformat(timespec="seconds"),
                  engine=f"PySpark {spark.version} ({spark.sparkContext.master}) + MLlib ALS",
                  total_works=total, pure_book_count=count, excluded_non_book_count=total-count,
                  total_ratings=ntrain+ntest, train_ratings=ntrain, test_ratings=ntest,
                  total_users=read("users").select("user_id").distinct().count(),
                  total_reviews=read("reviews").withColumn("work_id",F.col("work_id").cast("int"))
                  .join(ids,"work_id").count(),
                  global_avg_rating=round(mean, 4), bayesian_min_votes_m=M, als_metrics=metrics,
                  category_distribution=categories,
                  rating_distribution=[dict(bucket=b,count=distribution.get(b,0)) for b in BUCKETS],
                  top_authors=authors, publish_year_trend=years)
    analytics.parent.mkdir(parents=True, exist_ok=True)
    tmp = analytics.with_suffix(".tmp")
    tmp.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf8")
    tmp.replace(analytics)
    print("ANALYTICS_OK", analytics, flush=True)


def main():
    os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    from pyspark.sql import SparkSession
    load_dotenv(ROOT / ".env", interpolate=False)
    source = ROOT / os.getenv("RECOMMEND_DATA_DIR", "data/recommend")
    analytics = ROOT / os.getenv("SPARK_ANALYTICS_PATH", "data/spark_analytics.json")
    CACHE.mkdir(parents=True, exist_ok=True)
    spark = (SparkSession.builder.appName("LibraryALS-v2")
             .config("spark.sql.shuffle.partitions","8").config("spark.ui.enabled","false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        run(spark, source, analytics)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
