"""spark-submit --master local[4] data_pipeline/spark_analytics.py"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from data_pipeline import content_recommend as content
from data_pipeline.import_ratings import check, DATA, TRAIN
from shared.constants import BOOK_CATEGORIES

os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
from pyspark.sql import SparkSession, functions as F
from data_pipeline.spark_etl import M


def analyze(spark):
    def records(df):
        return json.loads(df.toPandas().to_json(orient="records",force_ascii=False))
    editions = spark.read.options(header=True,escape='"',mode="FAILFAST").csv(
        (DATA/"recommend/books.csv").as_posix())
    raw, distinct = editions.agg(F.count("*"),F.countDistinct("work_id")).first()
    books = spark.read.json(content.SOURCE.as_posix()).cache()
    n = books.count()
    check(n==distinct==2025 and raw==2211,"Unexpected work counts")
    check(books.select("raw_id").distinct().count()==n and
          not editions.join(books,editions.work_id==books.raw_id,"left_anti").take(1),"Catalog mismatch")
    rated = books.filter("rating_count>0")
    # Reproduce the actual training prior, not a mean of rounded book means.
    train = spark.read.options(header=True,escape='"',mode="FAILFAST").csv(TRAIN.as_posix())
    ratings,mean = train.agg(F.count("*"),F.avg(F.col("star").cast("int")*2)).first()
    check(ratings==books.agg(F.sum("rating_count")).first()[0]==115803,"Training count mismatch")
    categories = records(books.groupBy("category").agg(
        F.count("*").alias("count"),
        F.round(F.avg(F.when(F.col("rating_count")>0,F.col("rating"))),2).alias("avg_rating"),
        F.round(F.avg("weighted_score"),2).alias("avg_weighted_score")
    ).orderBy(F.desc("count"),"category"))
    check({x["category"] for x in categories}==set(BOOK_CATEGORIES),"Category mismatch")
    labels = ["9.0-10.0","8.5-8.9","8.0-8.4","7.0-7.9","<7.0"]
    bucket = (F.when(F.col("rating")>=9,labels[0]).when(F.col("rating")>=8.5,labels[1])
              .when(F.col("rating")>=8,labels[2]).when(F.col("rating")>=7,labels[3]).otherwise(labels[4]))
    counts = {r.bucket:r["count"] for r in rated.groupBy(bucket.alias("bucket")).count().collect()}
    # Normalize first credited author's spelling with the same rules as TF-IDF.
    lookup = content.CACHE/"author_names.jsonl"
    with lookup.open("w",encoding="utf8") as f:
        for b in content.catalog():
            f.write(json.dumps(dict(id=b["id"],name=content.author_name(b["author"])),ensure_ascii=False)+"\n")
    names = spark.read.json(lookup.as_posix())
    authors = records(books.join(names,"id").filter(~F.col("name").isin("未知作者",""))
                      .groupBy(F.col("name").alias("author")).agg(
                          F.count("*").alias("book_count"),
                          F.round(F.avg(F.when(F.col("rating_count")>0,F.col("rating"))),2).alias("avg_rating"))
                      .orderBy(F.desc("book_count"),"author").limit(20))
    years = records(books.filter("publish_year is not null").groupBy(
        F.concat((F.floor(F.col("publish_year")/10)*10).cast("string"),F.lit("s")).alias("decade")
        ).count().orderBy("decade"))
    result = dict(generated_at=datetime.now().isoformat(timespec="seconds"),
                  engine=f"PySpark {spark.version} ({spark.sparkContext.master})",
                  raw_row_count=raw,deduped_book_count=distinct,selected_book_count=n,
                  global_avg_rating=round(mean,2),bayesian_min_votes_m=M,
                  category_distribution=categories,
                  rating_distribution=[dict(bucket=b,count=counts.get(b,0)) for b in labels],
                  top_authors=authors,publish_year_trend=years)
    target = DATA/"spark_analytics.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    tmp.replace(target)
    print("ANALYTICS_OK",n,sum(counts.values()),sum(x["count"] for x in years),flush=True)


if __name__=="__main__":
    session = (SparkSession.builder.appName("LibraryAnalytics").config("spark.ui.enabled","false")
               .config("spark.sql.shuffle.partitions","8").getOrCreate())
    session.sparkContext.setLogLevel("ERROR")
    try:
        analyze(session)
        content.build(session)
    finally:
        session.stop()
