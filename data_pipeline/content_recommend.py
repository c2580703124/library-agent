"""Spark MLlib TF-IDF. Called by spark_analytics or run separately."""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data_pipeline.import_ratings import connect, check

DATA = ROOT/"data"
CACHE = DATA/"intermediate"
SOURCE = CACHE/"books_2025.jsonl"
SIM = CACHE/"book_similarities.csv"
MATRIX = CACHE/"tfidf_similarity.npz"
STOP = set("一本 本书 作者 出版 出版社 读者 作品 书中 内容 简介 推荐 这是 故事 他们 我们 自己 一个 一种 一个个 这本 这部 以及 通过 没有 可以 这个 什么 如何 因为 那些 已经 这样 其中 这些 进行 他们 两个 时候 一个 他们 还有 那个 不是 第一 也是 但是 一起 对于 还是 如果 作为 这是一部 可以 有些 有人 之后 可能 更多 自己 非常 the and for with that this from are book you your have will his not was its their more which all about into".split())


def catalog():
    with SOURCE.open(encoding="utf8") as f:
        rows = sorted(map(json.loads,f),key=lambda r:r["id"])
    check(len(rows)==len({r["id"] for r in rows})==2025,"Invalid work IDs")
    return rows


def author_name(value):
    name = re.sub(r"^(?:\[[^\]]+\]|【[^】]+】|（[^）]+）|\([^)]+\))\s*", "",
                  value.split(" / ")[0].strip())
    name = re.sub(r"\s+(?:图文|绘|图|著|编著)$","",name)
    return {"幾米":"几米","たかぎなおこ":"高木直子","東野圭吾":"东野圭吾"}.get(name,name)


def tokens(book, cut):
    def words(text):
        for t in cut(text.lower()):
            if (2<=len(t)<=24 and t not in STOP and not t.isdecimal()
                    and re.fullmatch(r"[\u3400-\u9fff0-9a-z+#]+",t)):
                yield t
    title = list(words(book["title"]))
    body = list(words(book["summary"]))
    # Cap repetition in long blurbs. Structured fields have their own tokens.
    from collections import Counter
    parts = [w for w,n in Counter(body).items() for _ in range(min(n,2))]
    parts += title*3
    author = author_name(book["author"])
    if author and author!="未知作者":
        parts += ["author_"+author]*3
    parts += ["category_"+book["category"]]*5
    for topic in book["tags"]:
        if topic!=book["category"]:
            parts += ["tag_"+topic]*5
    return parts


def build(spark):
    import jieba
    from pyspark.ml.feature import CountVectorizer, IDF, Normalizer
    books = catalog()
    source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    # Tokenize on driver for Windows compatibility; no Python workers required.
    path = CACHE/"tfidf_tokens.jsonl"
    with path.open("w",encoding="utf8") as f:
        for b in books:
            f.write(json.dumps({"id":b["id"],"tokens":tokens(b,jieba.cut)},ensure_ascii=False)+"\n")
    docs = spark.read.schema("id INT,tokens ARRAY<STRING>").json(path.as_posix())
    cv = CountVectorizer(inputCol="tokens",outputCol="tf",minDF=2.0,vocabSize=12000).fit(docs)
    tf = cv.transform(docs)
    weighted = IDF(inputCol="tf",outputCol="tfidf").fit(tf).transform(tf)
    features = (Normalizer(inputCol="tfidf",outputCol="unit",p=2.0).transform(weighted)
                .select("id","unit").orderBy("id").toPandas())
    ids = features.id.to_numpy(dtype=np.int32)
    check(ids.tolist()==[b["id"] for b in books],"Mismatched TF-IDF IDs")
    vectors = np.zeros((len(ids),len(cv.vocabulary)),dtype=np.float32)
    for i, vec in enumerate(features.unit):
        vectors[i,vec.indices] = vec.values
    check(np.allclose(np.linalg.norm(vectors,axis=1),1.0),"Zero TF-IDF row")
    sims = np.clip(vectors @ vectors.T,0,1)
    np.fill_diagonal(sims,0)
    check(np.isfinite(sims).all(), "Invalid similarities")
    tmp = MATRIX.with_suffix(".tmp.npz")
    np.savez_compressed(tmp,book_ids=ids,similarity=sims,sha256=source_hash)
    tmp.replace(MATRIX)
    eligible = np.array([b["source"]["item_type"]=="book" for b in books])
    tmp = SIM.with_suffix(".tmp")
    with tmp.open("w",encoding="utf8",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["book_id","similar_book_id","similarity"])
        for i,row in enumerate(sims):
            scores = np.where(eligible,row,-1)
            scores[i] = -1
            for j in np.argsort(-scores,kind="stable")[:6]:
                writer.writerow([ids[i],ids[j],f"{row[j]:.4f}"])
    tmp.replace(SIM)
    print("TFIDF_OK",len(ids),len(cv.vocabulary),len(read_pairs(books)))


def read_pairs(books):
    from collections import Counter
    ids = {x["id"] for x in books}
    candidates = {x["id"] for x in books if x["source"]["item_type"]=="book"}
    with SIM.open(encoding="utf8") as f:
        rows = [(int(x["book_id"]),int(x["similar_book_id"]),float(x["similarity"]))
                for x in csv.DictReader(f)]
    check(Counter(i for i,j,v in rows)==Counter({i:6 for i in ids}),"Incomplete Top 6")
    check(len({(i,j) for i,j,v in rows})==len(rows) and
          all(i!=j and j in candidates and 0<=v<=1 for i,j,v in rows),"Invalid Top 6")
    return rows


def publish():
    books = catalog()
    pairs = sorted(read_pairs(books))
    with np.load(MATRIX,allow_pickle=False) as matrix:
        check(str(matrix["sha256"])==hashlib.sha256(SOURCE.read_bytes()).hexdigest(),"Stale catalog")
        index = {v:i for i,v in enumerate(matrix["book_ids"].tolist())}
        sims = matrix["similarity"]
        check(all(abs(sims[index[a],index[b]]-s)<0.000051 for a,b,s in pairs),"Stale similarities")
    db = connect()
    try:
        with db.cursor() as cur:
            cur.execute("SELECT id,raw_id,title,author,category,tags,summary FROM books ORDER BY id")
            check([(i,w,t,a,c,json.loads(tags),s) for i,w,t,a,c,tags,s in cur]==
                  [(b["id"],b["raw_id"],b["title"],b["author"],b["category"],b["tags"],b["summary"])
                   for b in books],"MySQL book snapshot differs")
            cur.execute("""CREATE TABLE IF NOT EXISTS book_similarities(
                book_id INT NOT NULL, similar_book_id INT NOT NULL, similarity DOUBLE NOT NULL,
                PRIMARY KEY(book_id,similar_book_id), INDEX idx_book_sim_book_id(book_id,similarity DESC),
                FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE,
                FOREIGN KEY(similar_book_id) REFERENCES books(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            cur.execute("SELECT COUNT(*) FROM book_similarities")
            if not cur.fetchone()[0]:
                cur.executemany("INSERT INTO book_similarities (book_id,similar_book_id,similarity) VALUES (%s,%s,%s)",pairs)
            cur.execute("SELECT book_id,similar_book_id,similarity FROM book_similarities ORDER BY 1,2")
            check(list(cur.fetchall())==pairs,"Existing similarities differ, stopping without overwrite")
            db.commit()
            cur.execute("SELECT COUNT(*),COUNT(DISTINCT book_id),SUM(book_id=similar_book_id) FROM book_similarities")
            print("MYSQL_SIMILARITIES_OK",cur.fetchone())
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish",action="store_true",help="Load verified CSV to local MySQL only")
    if parser.parse_args().publish:
        publish()
    else:
        os.environ["PYSPARK_PYTHON"] = os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
        from pyspark.sql import SparkSession
        session = SparkSession.builder.appName("ContentTFIDF").getOrCreate()
        try:
            build(session)
        finally:
            session.stop()
