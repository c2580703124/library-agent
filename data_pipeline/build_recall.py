"""Build implicit ALS and co-reading candidates from the v2 training split."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data_pipeline.catalog import load_catalog
from data_pipeline.recall import CANDIDATES_PATH, USER_LIMIT, ITEM_LIMIT

ALS_ALPHA = 5.0
ALS_REG_PARAM = .12


def top_lists(scores, ids, limit):
    order = np.argsort(-scores, axis=1, kind="stable")[:, :limit]
    levels = np.take_along_axis(scores, order, axis=1)
    maxima = np.maximum(levels[:, :1], 1e-8)
    return np.where(levels > 0, ids[order], 0).astype(np.int32), np.maximum(levels, 0) / maxima


def build(spark, ratings, output):
    from pyspark.ml.recommendation import ALS
    from pyspark.sql import functions as F

    books, _ = load_catalog()
    ids = np.asarray(sorted(books), dtype=np.int32)
    train = (spark.read.options(header=True, escape='"', mode="FAILFAST").csv(ratings.as_posix())
             .filter(F.col("split") == "train").selectExpr(
                 "int(user_id) AS user_id", "int(work_id) AS book_id", "int(star) AS star", "date AS day"
             ).cache())
    events = train.orderBy("user_id", "book_id").toPandas()
    if (events.isna().any().any() or not set(events["book_id"]) <= books.keys()
            or not events["star"].between(1, 5).all()
            or events.duplicated(["user_id", "book_id"]).any()):
        raise ValueError("Invalid training ratings for candidate generation")
    model = ALS(userCol="user_id", itemCol="book_id", ratingCol="signal", implicitPrefs=True,
                alpha=ALS_ALPHA, rank=16, maxIter=12, regParam=ALS_REG_PARAM, seed=42,
                numUserBlocks=4, numItemBlocks=4, checkpointInterval=-1).fit(
                    train.withColumn("signal", F.col("star") - 3)
                )
    user_factors = model.userFactors.orderBy("id").toPandas()
    item_factors = model.itemFactors.orderBy("id").toPandas()
    users = user_factors["id"].to_numpy(dtype=np.int32)
    user_positions = np.searchsorted(users, events["user_id"])
    book_positions = np.searchsorted(ids, events["book_id"])
    item_positions = np.searchsorted(ids, item_factors["id"])
    features = np.stack(item_factors["features"]).astype(np.float32, copy=False)

    implicit = np.zeros((len(users), len(ids)), np.float32)
    implicit[:, item_positions] = np.maximum(
        np.stack(user_factors["features"]) @ features.T, 0.
    )
    aligned_features = np.zeros((len(ids), features.shape[1]), np.float32)
    aligned_features[item_positions] = features

    seen = np.zeros_like(implicit, dtype=bool)
    seen[user_positions, book_positions] = True
    scaled = seen.astype(np.float32) / np.sqrt(seen.sum(axis=0, dtype=np.float32) + 10.)
    coread = scaled.T @ scaled
    np.fill_diagonal(coread, 0.)
    item_ids, item_scores = top_lists(coread, ids, ITEM_LIMIT)

    # Same shrinkage, recency and rating weights used by the previous offline recommender.
    days = events["day"].to_numpy(dtype="datetime64[D]").astype(np.int64)
    if (days < 0).any():
        raise ValueError("Invalid training date")
    last_day = np.zeros(len(users), dtype=np.int64)
    np.maximum.at(last_day, user_positions, days)
    weights = np.array([0., 0., 0., .15, 1., 1.5], dtype=np.float32)
    interest = np.zeros_like(implicit)
    interest[user_positions, book_positions] = (
        weights[events["star"]] * (.2 + .8 * 2 ** (-(last_day[user_positions] - days) / 120.))
    )
    personal_coread = interest @ coread
    implicit[seen] = 0.
    personal_coread[seen] = 0.
    implicit_ids, implicit_scores = top_lists(implicit, ids, USER_LIMIT)
    coread_ids, coread_scores = top_lists(personal_coread, ids, USER_LIMIT)

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        temporary = Path(folder) / output.name
        np.savez_compressed(temporary, book_ids=ids, user_ids=users, implicit_ids=implicit_ids,
                            implicit_scores=implicit_scores, coread_ids=coread_ids,
                            coread_scores=coread_scores, item_ids=item_ids, item_scores=item_scores,
                            als_item_factors=aligned_features, als_alpha=ALS_ALPHA,
                            als_reg_param=ALS_REG_PARAM)
        temporary.replace(output)
    print(f"RECALL_OK users={len(users)} books={len(ids)} training_rows={len(events)} path={output}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ratings", type=Path,
                        default=ROOT / os.getenv("RECOMMEND_DATA_DIR", "data/recommend") / "ratings.csv")
    parser.add_argument("--output", type=Path, default=ROOT / CANDIDATES_PATH)
    args = parser.parse_args()
    os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    from pyspark.sql import SparkSession
    spark = (SparkSession.builder.appName("BookCandidateRecall")
             .config("spark.ui.enabled", "false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        build(spark, args.ratings, args.output)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
