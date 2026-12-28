"""Offline Spark ALS. From project root: spark-submit --master local[4] data_pipeline/als_recommend.py"""
import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = DATA / "intermediate"
OUT = DATA / "als"
TRAIN = CACHE / "profile_train.csv"
K = 20
PARAMS = dict(rank=16, maxIter=12, regParam=0.12, seed=42, numUserBlocks=4,
              numItemBlocks=4, checkpointInterval=-1)
ALPHA = 5.0
os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable


def check(ok, message):
    if not ok:
        raise ValueError(message)


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def snapshot():
    return hashlib.sha256(TRAIN.read_bytes()).hexdigest()


def fit():
    from pyspark.sql import SparkSession, functions as F
    from pyspark.ml.recommendation import ALS

    digest = snapshot()
    spark = (SparkSession.builder.appName("LibraryALS")
             .config("spark.ui.enabled","false").config("spark.sql.shuffle.partitions","8")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        train = (spark.read.options(header=True, escape='"', mode="FAILFAST")
                 .csv(TRAIN.as_posix()).selectExpr("int(user_id) user_id", "int(book_id) book_id",
                                                   "int(star) star").cache())
        check(train.count()==train.dropna().count()==train.distinct().count()==115803, "Bad training file")
        check(not train.filter("star NOT BETWEEN 1 AND 5").take(1), "Invalid stars")
        # Ranking confidence: 4 and 5 stars express positive preference. For Spark
        # implicit ALS negative values increase confidence in zero preference.
        train = train.withColumn("signal", F.col("star")-3)
        arrays = {"sha256":digest, "spark_version":spark.version}
        for mode in ("implicit","explicit"):
            implicit = mode == "implicit"
            model = ALS(userCol="user_id", itemCol="book_id",
                        ratingCol="signal" if implicit else "star",
                        implicitPrefs=implicit, alpha=ALPHA if implicit else 1.0, **PARAMS).fit(train)
            for side, frame, n in (("user",model.userFactors,5000),("book",model.itemFactors,1925)):
                factors = frame.orderBy("id").toPandas()
                ids = factors["id"].to_numpy(dtype=np.int32)
                mat = np.stack(factors["features"]).astype(np.float32)
                check(mat.shape==(n,PARAMS["rank"]) and np.isfinite(mat).all(), "Invalid factors")
                check(np.array_equal(ids,arrays.setdefault(side+"_ids",ids)), "ID mismatch")
                arrays[mode+"_"+side] = mat
            print("FITTED",mode,flush=True)
        check(snapshot()==digest,"Training changed")
        OUT.mkdir(exist_ok=True)
        tmp = OUT/"factors.tmp.npz"
        np.savez_compressed(tmp,**arrays)
        tmp.replace(OUT/"factors.npz")
    finally:
        spark.stop()



def load_data():
    with (CACHE/"books_2025.jsonl").open(encoding="utf8") as f:
        books = {r["id"]: r for r in map(json.loads, f)}
    ids = {r["raw_id"]: i for i,r in books.items()}
    check(len(ids)==len(books)==2025, "Catalog mismatch")
    train, test = {}, {}
    for row in csv_rows(DATA/"recommend/ratings.csv"):
        pair = (int(row["user_id"]), ids[int(row["work_id"])])
        check(pair not in train and pair not in test, "Duplicate user/work")
        {"train":train, "test":test}[row["split"]][pair] = (int(row["star"]), row["date"])
    export = {(int(x["user_id"]), int(x["book_id"])):(int(x["star"]), x["rating_date"])
              for x in csv_rows(TRAIN)}
    check(export==train and len(train)==115803 and len(test)==6670, "Training snapshot mismatch")
    seen, likes, popularity, last = defaultdict(set), Counter(), Counter(), {}
    for (uid,bid),(star,day) in train.items():
        seen[uid].add(bid)
        popularity[bid] += 1
        likes[uid] += int(star>=4)
        last[uid] = max(last.get(uid,""),day)
    check(all(day>last[u] for (u,_),(_,day) in test.items()), "Invalid time split")
    return books, seen, likes, popularity, test


def metrics(recs, relevant):
    precision, recall, ndcg, hits = [], [], [], []
    weights = [1/math.log2(i+2) for i in range(K)]
    for u, truth in relevant.items():
        ranks = [j for j,b in enumerate(recs[u]) if b in truth]
        hits.append(len(ranks))
        precision.append(len(ranks)/K)
        recall.append(len(ranks)/len(truth))
        ndcg.append(sum(weights[j] for j in ranks)/sum(weights[:len(truth)]))
    return dict(hits=sum(hits), users_hit=sum(n>0 for n in hits),
                hit_rate=sum(n>0 for n in hits)/len(hits), precision=float(np.mean(precision)),
                recall=float(np.mean(recall)), ndcg=float(np.mean(ndcg)),
                distinct_recommended=len({b for values in recs.values() for b in values}))


def report():
    books, seen, likes, popularity, test = load_data()
    with np.load(OUT/"factors.npz",allow_pickle=False) as model:
        check(str(model["sha256"])==snapshot(), "Stale factors")
        users = model["user_ids"].tolist()
        items = model["book_ids"].tolist()
        check(users==sorted(seen) and items==sorted(popularity), "Factor ID mismatch")
        ui, bi = ({v:i for i,v in enumerate(ids)} for ids in (users,items))
        candidates = [b for b in items if books[b]["source"]["item_type"]=="book"]
        bi_in_candidates = {b:j for j,b in enumerate(candidates)}
        cols = [bi[b] for b in candidates]
        # Exact full ranking, no negative sampling. Stable ID order breaks ties.
        scores = model["implicit_user"] @ model["implicit_book"][cols].T
        book_ids = np.array(candidates)
        hot = sorted(candidates,key=lambda b:(-popularity[b],b))
        recs, baseline, fallbacks = {}, {}, []
        tmp = OUT/"top20.tmp"
        with tmp.open("w",encoding="utf-8-sig",newline="") as f:
            w = csv.writer(f,lineterminator="\n")
            w.writerow("user_id rank book_id work_id title author category score strategy".split())
            for u, row in zip(users,scores,strict=True):
                baseline[u] = [b for b in hot if b not in seen[u]][:K]
                if not likes[u] or not np.any(row):
                    fallbacks.append(u)
                    picks = [(b,"") for b in baseline[u]]
                    strategy = "popular"
                else:
                    row[[bi_in_candidates[b] for b in seen[u] if b in bi_in_candidates]] = -np.inf
                    order = np.argsort(-row,kind="stable")[:K]
                    check(np.isfinite(row[order]).all(),"Too few candidates")
                    picks = [(int(book_ids[i]), f"{row[i]:.8f}") for i in order]
                    strategy = "implicit_als"
                recs[u] = [b for b,_ in picks]
                check(len(set(recs[u]))==K and seen[u].isdisjoint(recs[u]),"Invalid list")
                for rank,(b,score) in enumerate(picks,1):
                    x = books[b]
                    w.writerow([u,rank,b,x["raw_id"],x["title"],x["author"],x["category"],score,strategy])
        tmp.replace(OUT/"top20.csv")
        # Only now use held-out scores. Cold books stay in the ranking denominator.
        truth, errors, cold = defaultdict(set), [], []
        eu, eb = model["explicit_user"], model["explicit_book"]
        with (OUT/"test_predictions.csv").open("w",encoding="utf8",newline="") as f:
            w = csv.writer(f,lineterminator="\n")
            w.writerow("user_id book_id work_id star predicted_star rank_at_20 is_book cold".split())
            for (u,b),(star,_) in sorted(test.items()):
                book = books[b]["source"]["item_type"]=="book"
                if star>=4 and book:
                    truth[u].add(b)
                pred = ""
                if b in bi:
                    pred = float(eu[ui[u]] @ eb[bi[b]])
                    errors.append(pred-star)
                else:
                    cold.append(b)
                pos = recs[u].index(b)+1 if b in recs[u] else ""
                w.writerow([u,b,books[b]["raw_id"],star,pred,pos,int(book),int(b not in bi)])
        results = dict(spark=str(model["spark_version"]),params=PARAMS,alpha=ALPHA,
                       train_rows=sum(popularity.values()),test_rows=len(test),
                       test_users=len({u for u,_ in test}),users=len(users), k=K,
                       candidate_books=len(candidates),fallback_user_ids=fallbacks,
                       ranking_users=len(truth),relevant_books=sum(map(len,truth.values())),
                       excluded_nonbook_positives=sum(star>=4 and books[b]["source"]["item_type"]!="book"
                                                      for (_,b),(star,_) in test.items()),
                       cold_positives=sum(b not in bi for vals in truth.values() for b in vals),
                       implicit_als=metrics(recs,truth), popularity=metrics(baseline,truth),
                       explicit_als=dict(scored=len(errors),cold_rows=len(cold),cold_items=len(set(cold)),
                                         coverage=len(errors)/len(test),mae=float(np.mean(np.abs(errors))),
                                         rmse=float(np.sqrt(np.mean(np.square(errors))))))
        text = json.dumps(results,ensure_ascii=False,indent=2,allow_nan=False)
        (OUT/"metrics.json").write_text(text+"\n",encoding="utf8")
        print(text)


if __name__ == "__main__":
    if "--evaluate-only" not in sys.argv:
        load_data()
        fit()
    report()
