"""Offline hybrid ranking for historical users. Do not match these IDs to live accounts."""
import argparse
import csv
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from data_pipeline.als_recommend import (OUT as ALS_DIR, DATA, CACHE, TRAIN, PARAMS, ALPHA,
                                         check, csv_rows, snapshot, load_data)

OUT = DATA / "hybrid"
VALID = CACHE / "als_validation.npz"


def validation_factors():
    """Retrain on each user's earlier training days only, never touching the test set."""
    from pyspark.ml.recommendation import ALS
    from pyspark.sql import SparkSession, Window, functions as F
    spark = (SparkSession.builder.appName("ALS-validation").config("spark.ui.enabled","false")
             .config("spark.sql.shuffle.partitions","8").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        digest = snapshot()
        df = (spark.read.options(header=True, escape='"', mode="FAILFAST").csv(TRAIN.as_posix())
              .selectExpr("int(user_id) user_id","int(book_id) book_id","int(star)-3 signal","rating_date"))
        window = Window.partitionBy("user_id")
        earlier = (df.withColumn("last", F.max("rating_date").over(window))
                   .withColumn("first", F.min("rating_date").over(window))
                   .filter("rating_date < last OR first=last")
                   .orderBy("user_id","book_id").cache())
        n = earlier.count()
        model = ALS(userCol="user_id",itemCol="book_id",ratingCol="signal",
                    implicitPrefs=True,alpha=ALPHA,**PARAMS).fit(earlier)
        arrays = dict(sha256=digest,n=n)
        for side, frame in (("user",model.userFactors),("book",model.itemFactors)):
            factors = frame.orderBy("id").toPandas()
            arrays[side+"_ids"] = factors["id"].to_numpy(dtype=np.int32)
            arrays["implicit_"+side] = np.stack(factors["features"]).astype(np.float32)
        check(snapshot()==digest,"Training data changed")
        tmp = VALID.with_suffix(".tmp.npz")
        np.savez_compressed(tmp,**arrays)
        tmp.replace(VALID)
        print("VALIDATION_FIT_OK",n)
    finally:
        spark.stop()



# Priority order for tie-breaking is fixed before evaluation. Each row sums to one.
COMPONENTS = ("als","neighbors","tfidf","profile","popularity")
GRID = [
    (.50,.20,.15,.10,.05),(.35,.40,.10,.10,.05),(.20,.55,.10,.10,.05),
    (.15,.65,.10,.05,.05),(.10,.75,.08,.04,.03),(.05,.80,.08,.04,.03),
    (.25,.45,.20,.05,.05),(.25,.25,.25,.15,.10),(.65,.10,.10,.10,.05),
    (.25,.30,.10,.25,.10),(.40,.10,.30,.15,.05),(.10,.45,.25,.15,.05),
    (.15,.45,.05,.25,.10),(.20,.60,.05,.05,.10),(.55,.30,.05,.05,.05),
]


def unit_max(values):
    return values / np.maximum(values.max(axis=1,keepdims=True),1e-8)


def split_history():
    rows = [(int(r["user_id"]),int(r["book_id"]),int(r["star"]),date.fromisoformat(r["rating_date"]))
            for r in csv_rows(TRAIN)]
    days = defaultdict(set)
    for u,b,s,d in rows:
        days[u].add(d)
    cut = {u:max(ds) for u,ds in days.items() if len(ds)>1}
    earlier, validation = [], {}
    for u,b,s,d in rows:
        if cut.get(u)==d:
            validation[u,b]=(s,d)
        else:
            earlier.append((u,b,s,d))
    return rows,earlier,validation


def signals(books, history, factors, similarity, book_ids):
    """Use only the supplied training history to rebuild preferences and neighbors."""
    with np.load(factors,allow_pickle=False) as m:
        check(str(m["sha256"])==snapshot(),"Stale ALS factors")
        users, items = m["user_ids"].tolist(),m["book_ids"].tolist()
        if "n" in m:
            check(int(m["n"])==len(history),"Validation split differs")
        A, B = m["implicit_user"],m["implicit_book"]
    user_ix = {u:i for i,u in enumerate(users)}
    idx = {b:i for i,b in enumerate(book_ids)}
    check(sorted({u for u,_,_,_ in history})==users and
          sorted({b for _,b,_,_ in history})==items,"Factor mismatch")
    shape = (len(users),len(book_ids))
    seen = np.zeros(shape,dtype=bool)
    last = defaultdict(int)
    for u,b,s,d in history:
        last[u] = max(last[u],d.toordinal())
    interest = np.zeros(shape,np.float32)
    for u,b,s,d in history:
        i,j = user_ix[u],idx[b]
        seen[i,j] = True
        # Recent choices carry more weight, older ones retain a long-term floor.
        time_weight = .2 + .8*2**(-(last[u]-d.toordinal())/120)
        interest[i,j] = time_weight * {1:0,2:0,3:.15,4:1,5:1.5}[s]
    eligible = np.array([books[b]["source"]["item_type"]=="book" for b in book_ids])
    excluded = seen | ~eligible
    freq = seen.sum(axis=0).astype(np.float32)
    # Co-reading cosine with 10 pseudo-observations to damp rare pairs.
    scaled = seen.astype(np.float32)/np.sqrt(freq+10)
    neighbors = scaled.T @ scaled
    np.fill_diagonal(neighbors,0)
    als = np.zeros(shape,np.float32)
    als[:,[idx[b] for b in items]] = A @ B.T
    np.maximum(als,0,out=als)
    # Recompute each fold from its own rows, including co-reading and popularity.
    # Users have individual cutoffs, not a single global calendar cutoff.
    profile = np.zeros(shape,np.float32)
    for field, weight in [("topic",.75),("category",.25)]:
        tags = [books[b]["source"]["primary_tag"] if field=="topic" else books[b]["category"] for b in book_ids]
        lookup = {name:j for j,name in enumerate(sorted(set(tags)))}
        tag_index = [lookup[name] for name in tags]
        membership = np.eye(len(lookup),dtype=np.float32)[tag_index]
        pref = unit_max(interest @ membership)
        profile += weight*pref[:,tag_index]
    parts = [als, interest @ neighbors, interest @ similarity, profile,
             np.broadcast_to(np.log1p(freq),shape).copy()]
    for part in parts:
        part[excluded]=0
        part /= np.maximum(part.max(axis=1,keepdims=True),1e-8)
    check(all(np.isfinite(p).all() for p in parts),"Non-finite signal")
    return users, parts, excluded, freq


def rank(scores, excluded, users, ids):
    scores[excluded] = -np.inf
    result = {}
    for uid, row in zip(users,scores,strict=True):
        # Full sort and deterministic ID tie breaking. Only 2025 candidates.
        order = np.argsort(-row,kind="stable")[:20]
        check(np.isfinite(row[order]).all(),"Insufficient books")
        result[uid] = [ids[j] for j in order]
    return result


def blend(parts,weights):
    check(abs(sum(weights)-1)<1e-6,"Invalid weights")
    total = np.zeros_like(parts[0])
    for a,w in zip(parts,weights,strict=True):
        total += a*w
    return total


def positives(books, holdout):
    truth = defaultdict(set)
    for (uid,b),(star,_) in holdout.items():
        if star>=4 and books[b]["source"]["item_type"]=="book":
            truth[uid].add(b)
    return truth


def evaluate(recs,truth,k):
    discounts = np.array([1/math.log2(i+2) for i in range(k)])
    hits, recalls, ndcgs = [], [], []
    for u, relevant in truth.items():
        matched = [j for j,b in enumerate(recs[u][:k]) if b in relevant]
        hits.append(len(matched))
        recalls.append(len(matched)/len(relevant))
        ndcgs.append(sum(discounts[j] for j in matched)/discounts[:len(relevant)].sum())
    n = len(truth)
    return dict(k=k,users=n,hits=sum(hits),users_hit=sum(x>0 for x in hits),
                hit_rate=sum(x>0 for x in hits)/n,precision=sum(hits)/(n*k),
                recall=float(np.mean(recalls)),micro_recall=sum(hits)/sum(map(len,truth.values())),
                ndcg=float(np.mean(ndcgs)),
                distinct_recommended=len({b for row in recs.values() for b in row[:k]}))


def tune(books,history,validation,sim,ids):
    users, parts, mask, _ = signals(books,history,VALID,sim,ids)
    truth = positives(books,validation)
    trials = []
    for weights in GRID:
        recs = rank(blend(parts,weights),mask,users,ids)
        trials.append(dict(weights=dict(zip(COMPONENTS,weights)),**evaluate(recs,truth,20)))
    best = max(range(len(trials)), key=lambda i:trials[i]["ndcg"])
    return GRID[best],trials


def compare(als,hybrid,truth):
    # Paired bootstrap for user-level differences, fixed model and test users.
    def user_stats(r,u):
        idx = [j for j,b in enumerate(r[u]) if b in truth[u]]
        return int(bool(idx)),len(idx)/len(truth[u]),len(idx)/20
    delta = np.array([user_stats(hybrid,u) for u in truth])-np.array([user_stats(als,u) for u in truth])
    rng = np.random.default_rng(42)
    boot = np.array([delta[rng.integers(len(delta),size=len(delta))].mean(axis=0)
                     for _ in range(2000)])
    return {name:dict(delta=float(values.mean()),ci95=np.quantile(boot[:,j],[.025,.975]).tolist())
            for j,(name,values) in enumerate(zip(("hit_rate","recall","precision"),delta.T))}


def run():
    import hashlib
    from data_pipeline.content_recommend import MATRIX,SOURCE
    books, seen, likes, popularity, test = load_data()
    with np.load(MATRIX,allow_pickle=False) as m:
        ids = m["book_ids"].tolist()
        sim = m["similarity"]
        check(ids==sorted(books) and str(m["sha256"])==hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              "Rebuild TF-IDF")
    full, earlier, validation = split_history()
    weights,trials = tune(books,earlier,validation,sim,ids)
    print("WEIGHTS",weights,flush=True)
    users,parts,mask,freq = signals(books,full,ALS_DIR/"factors.npz",sim,ids)
    idx = {b:i for i,b in enumerate(ids)}
    scores = blend(parts,weights)
    cold_users = [u for u in users if not likes[u]]
    for i,u in enumerate(users):
        if not likes[u]:
            scores[i] = parts[-1][i]
    hybrid = rank(scores,mask,users,ids)
    hot = rank(parts[-1].copy(),mask,users,ids)
    standalone = rank(parts[2].copy(),mask,users,ids)
    neighbors = rank(parts[1].copy(),mask,users,ids)
    als = defaultdict(list)
    for row in csv_rows(ALS_DIR/"top20.csv"):
        u = int(row["user_id"])
        check(int(row["rank"])==len(als[u])+1,"Unexpected ALS order")
        als[u].append(int(row["book_id"]))
    rankings = dict(popular=hot,als=als,tfidf=standalone,neighbors=neighbors,hybrid=hybrid)
    for recs in rankings.values():
        check(sorted(recs)==users and len(users)==5000,"User mismatch")
        for i,u in enumerate(users):
            check(len(recs[u])==len(set(recs[u]))==20 and all(not mask[i,idx[b]] for b in recs[u]),
                  "Invalid recommendations")
    truth = positives(books,test)
    results = {name:[evaluate(rec,truth,k) for k in (5,10,20)] for name,rec in rankings.items()}
    original = json.loads((ALS_DIR/"metrics.json").read_text(encoding="utf8"))
    for name,key in [("popular","popularity"),("als","implicit_als")]:
        for metric,old in original[key].items():
            check(abs(old-results[name][-1][metric])<1e-9, "Baseline mismatch: "+metric)
    summary = dict(train_size=len(full), validation_fit=len(earlier), validation_size=len(validation),
                   validation_ndcg20=max(t["ndcg"] for t in trials),
                   weights=dict(zip(COMPONENTS,weights)),fallback_users=cold_users,
                   test_size=len(test),ranking_users=len(truth),positives=sum(map(len,truth.values())),
                   single_positive_users=sum(len(v)==1 for v in truth.values()),
                   precision_ceiling20=sum(min(len(v),20) for v in truth.values())/(20*len(truth)),
                   cold_positive_count=sum(not popularity[b] for r in truth.values() for b in r),
                   cold_recommended=sum(not popularity[b] for row in hybrid.values() for b in row),
                   metrics=results,hybrid_minus_als_at20=compare(als,hybrid,truth),
                   hybrid_minus_neighbors_at20=compare(neighbors,hybrid,truth))
    OUT.mkdir(exist_ok=True)
    tmp = OUT/"top20.tmp"
    with tmp.open("w",encoding="utf-8-sig",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow("user_id rank book_id work_id title author category score strategy".split()+list(COMPONENTS))
        for i,u in enumerate(users):
            for k,b in enumerate(hybrid[u],1):
                j = idx[b]
                row = books[b]
                w.writerow([u,k,b,row["raw_id"],row["title"],row["author"],row["category"],
                            f"{scores[i,j]:.7f}","hybrid" if likes[u] else "popular",
                            *[f"{p[i,j]:.7f}" for p in parts]])
    tmp.replace(OUT/"top20.csv")
    for filename,obj in [("metrics",summary),("validation",trials)]:
        (OUT/(filename+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2,
                                                      allow_nan=False)+"\n",encoding="utf8")
    with (OUT/"comparison.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=["method",*results["als"][0]],lineterminator="\n")
        writer.writeheader()
        for name,reports in results.items():
            writer.writerows(dict(method=name,**r) for r in reports)
    print("HYBRID_OK",results["hybrid"][-1],summary["hybrid_minus_als_at20"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit-validation",action="store_true",help="Only fit inner-fold Spark ALS")
    parser.add_argument("--reuse-validation",action="store_true",help="Use existing inner-fold factors")
    args = parser.parse_args()
    if not args.reuse_validation:
        validation_factors()
    if not args.fit_validation:
        run()
