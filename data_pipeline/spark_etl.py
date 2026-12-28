"""Run from the repository root: spark-submit data_pipeline/spark_etl.py"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

from pyspark.sql import SparkSession, functions as F
from shared.constants import BOOK_CATEGORIES

DATA = ROOT / "data"
OUT = DATA / "intermediate" / "etl_2025.jsonl"
M = 20  # number of prior votes for this small training sample
TOPICS = {
    "计算机": "编程",
    "文学小说": "青春文学 推理 中国文学 经典名著 文学评论 武侠小说 散文随笔 外国文学 诗歌 悬疑惊悚",
    "经济理财": "投资 经济学",
    "艺术设计": "绘本漫画 用户体验设计 影视音乐",
    "生活科普": "生活方式 旅行纪实 家庭教育 科普",
    "历史传记": "传记回忆录 历史文化",
    "心理成长": "心理学 人际沟通",
    "社会科学": "社会文化",
    "哲学宗教": "哲学美学",
}
TITLES = {
    "科幻奇幻": "三体 三体Ⅱ 三体Ⅲ 地光 海底两万里 时间旅行者的妻子 神秘岛",
    "哲学宗教": "西方哲学史",
    "自然科学": "发现之旅 国家地理终极观星指南 猿猴的把戏",
    "商业管理": "认识商业（插图修订第10版） 谈判是什么 人人都是产品经理",
    "社会科学": "乌合之众 社会心理学",
    "历史传记": "史记（全十册） 明朝那些事儿（1-9）",
    "文学小说": "乌衣巷",
    "计算机": "浪潮之巅",
}


def lookup(groups, column):
    pairs = [v for key, words in groups.items() for word in words.split()
             for v in (F.lit(word), F.lit(key))]
    return F.create_map(*pairs)[F.col(column)]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build(spark):
    def read(name):
        return spark.read.options(header=True, escape='"', mode="FAILFAST").csv(
            (DATA / "recommend" / name).as_posix())

    works = read("works.csv").withColumn("work_id", F.col("work_id").cast("int")).cache()
    ratings = read("ratings.csv").selectExpr(
        "int(work_id) work_id", "int(user_id) user_id", "int(star) star", "split").cache()
    require(works.count() == works.select("work_id").distinct().count() == 2025,
            "Expected 2025 unique works")
    require(not works.filter("work_id is null or work_id <= 0 or book_name is null or "
                             "trim(book_name) = '' or description is null or train_count is null "
                             "or int(train_count) is null").take(1), "Invalid works")
    require(not ratings.filter("user_id is null or work_id is null or star is null or "
                               "star not between 1 and 5 or split is null or "
                               "split not in ('train','test')").take(1), "Invalid ratings")
    require(ratings.count() == ratings.select("user_id", "work_id").distinct().count() == 122473,
            "Unexpected rating count or duplicate user/work")
    require(not ratings.join(works, "work_id", "left_anti").take(1), "Unknown work_id")
    train = ratings.where("split='train'")
    n, mean = train.agg(F.count("*"), F.avg(F.col("star") * 2)).first()
    require(n == 115803, "Unexpected training split")
    stats = train.groupBy("work_id").agg(F.count("*").alias("rating_count"),
                                         F.sum(F.col("star") * 2).alias("points"))
    frame = (works.join(stats, "work_id", "left").fillna(0, ["rating_count", "points"])
             .withColumn("category", F.coalesce(lookup(TITLES, "book_name"),
                                                lookup(TOPICS, "primary_tag")))
             .withColumn("rating", F.when(F.col("rating_count") > 0,
                         F.round(F.col("points") / F.col("rating_count"), 1)).otherwise(0.0))
             .withColumn("weighted_score", F.round((F.col("points") + M * mean) /
                                                    (F.col("rating_count") + M), 4)))
    # Only the small, ordered work table crosses the JVM boundary.
    rows = frame.orderBy("work_id").toPandas().to_dict("records")
    require({x["category"] for x in rows} == set(BOOK_CATEGORIES), "Check category mapping")
    result = []
    import csv
    with (DATA / "recommend/book_id_map.csv").open(encoding="utf-8-sig") as f:
        ids = {int(x["work_id"]): int(x["book_id"]) for x in csv.DictReader(f)}
    require(len(ids) == len(set(ids.values())) == len(rows), "Invalid ID map")
    for row in rows:
        require(row["item_type"] == "book", "Unexpected non-book")
        idx = ids[int(row["work_id"])]
        require(int(row["train_count"]) == row["rating_count"], "Training counts disagree")
        source = {k: row[k] for k in works.columns}
        tags = list(dict.fromkeys([row["primary_tag"], row["category"]]))
        result.append(dict(id=idx, raw_id=int(row["work_id"]), title=row["book_name"].strip(),
                           author=row["author"] or "未知作者", publisher=row["publisher"] or "",
                           publish_year=int(row["pub_year"]) if row["pub_year"] else None,
                           price="", rating=row["rating"], rating_count=row["rating_count"],
                           weighted_score=row["weighted_score"], category=row["category"],
                           tags=tags, summary=row["description"], cover_url=row["cover_url"],
                           source=source))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    with tmp.open("w", encoding="utf8") as f:
        for obj in result:
            f.write(json.dumps(obj, ensure_ascii=False, allow_nan=False) + "\n")
    tmp.replace(OUT)
    print(f"ETL_OK works={len(result)} training={n} mean={mean:.6f} m={M} path={OUT}")


if __name__ == "__main__":
    session = (SparkSession.builder.appName("LibraryETL").master("local[*]")
               .config("spark.sql.shuffle.partitions", "8").config("spark.ui.enabled", "false")
               .getOrCreate())
    session.sparkContext.setLogLevel("ERROR")
    try:
        build(session)
    finally:
        session.stop()
