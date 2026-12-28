"""python -m data_pipeline.build_embeddings [--check]"""
import argparse
import csv
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import numpy as np

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from data_pipeline.catalog import ROOT, database_path, load_catalog, path_of
from data_pipeline import embedding as emb


def fetch(client, texts):
    for attempt in range(5):
        delay = 2**attempt
        try:
            return emb.embed(client,texts,timeout=25)
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in (400,413,422) and len(texts)>1:
                middle = len(texts)//2
                return np.vstack([fetch(client,texts[:middle]),fetch(client,texts[middle:])])
            if status != 429 and status < 500:
                raise RuntimeError(f"Embedding HTTP {status}; check account and input") from None
            hint = exc.response.headers.get("Retry-After","")
            if hint.isdigit():
                delay = max(delay,int(hint))
        except (httpx.RequestError,ValueError,TypeError,KeyError,OverflowError):
            pass
        if attempt<4:
            time.sleep(delay)
    raise RuntimeError("Embedding failed after retries. Valid batches are cached; rerun to resume.")


def build(books, vectors, mapping, cache, batch=32, workers=4):
    if not emb.api_key():
        raise ValueError("缺少 EMBEDDING_API_KEY，未请求外部服务，原有文件保持不变。")
    emb.endpoint()
    ids = sorted(books)
    cache.mkdir(exist_ok=True,parents=True)
    groups = [ids[start:start+batch] for start in range(0,len(ids),batch)]
    batches = [None] * len(groups)
    with httpx.Client() as client, ThreadPoolExecutor(max_workers=workers) as pool:
        def embed_group(group):
            path = cache / (emb.fingerprint(books,group)+".npy")
            try:
                return emb.normalize(np.load(path,allow_pickle=False),len(group))
            except (OSError,ValueError,EOFError):
                arr = fetch(client, [emb.book_text(books[i]) for i in group])
                time.sleep(.4)
                with TemporaryDirectory(dir=cache) as directory:
                    tmp = Path(directory) / path.name
                    np.save(tmp,arr,allow_pickle=False)
                    tmp.replace(path)
                return arr

        tasks = {pool.submit(embed_group,group): index for index,group in enumerate(groups)}
        finished = 0
        try:
            for task in as_completed(tasks):
                arr = task.result()
                batches[tasks[task]] = arr
                finished += len(arr)
                print(f"{finished}/{len(ids)}",flush=True)
        except BaseException:
            for task in tasks:
                task.cancel()
            raise
    vectors.parent.mkdir(exist_ok=True,parents=True)
    mapping.parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=vectors.parent) as tmp:
        v = Path(tmp)/"vectors.npy"
        m = Path(tmp)/"ids.json"
        np.save(v,emb.normalize(np.vstack(batches),len(ids)),allow_pickle=False)
        m.write_text(json.dumps(ids),encoding="utf8")
        meta = v.with_suffix(".meta.json")
        meta.write_text(json.dumps(dict(model=emb.MODEL,catalog=emb.fingerprint(books,ids),
                                        sha256=hashlib.sha256(v.read_bytes()).hexdigest())),encoding="utf8")
        emb.load_vectors(books,v,m)
        # Publish checksum first so readers reject a partially replaced pair.
        meta.replace(vectors.with_suffix(".meta.json"))
        new_map = mapping.with_suffix(".tmp.json")
        new_map.write_bytes(m.read_bytes())
        new_map.replace(mapping)
        v.replace(vectors)
    matrix,_ = emb.load_vectors(books,vectors,mapping)
    print("EMBEDDINGS_OK",matrix.shape,matrix.dtype)


def embedding_catalog():
    if database_path().exists():
        books, _ = load_catalog()
        return books
    source = path_of(os.getenv("RECOMMEND_DATA_DIR", "data/recommend")) / "works.csv"
    books = {}
    with source.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["item_type"] != "book":
                continue
            book_id = int(row["work_id"])
            if book_id in books:
                raise ValueError(f"Duplicate work ID: {book_id}")
            books[book_id] = dict(title=row["book_name"].strip(),
                                  author=row["author"].strip() or "未知作者",
                                  category=row["primary_tag"], summary=row["description"])
    if len(books) != 2025:
        raise ValueError("Expected 2,025 pure books in works.csv")
    return books


def main():
    parser = argparse.ArgumentParser(description="Build SiliconFlow BGE book embeddings")
    parser.add_argument("--check",action="store_true",help="Inspect inputs without API calls")
    parser.add_argument("--batch",type=int,default=32,choices=range(1,65),metavar="1..64")
    parser.add_argument("--workers",type=int,default=4,choices=range(1,9),metavar="1..8")
    args = parser.parse_args()
    books = embedding_catalog()
    vectors = path_of(os.getenv("VECTORS_PATH",emb.VECTORS))
    mapping = path_of(os.getenv("BOOK_ID_MAP_PATH",emb.ID_MAP))
    print(f"books={len(books)} model={emb.MODEL} dim={emb.EMBEDDING_DIM} key={bool(emb.api_key())}")
    if args.check:
        print("longest_input_chars",max(len(emb.book_text(b)) for b in books.values()))
        if vectors.is_file() and mapping.is_file():
            print("Verified",emb.load_vectors(books,vectors,mapping)[0].shape)
        else:
            print("No vector pair. Keyword search and shelf recommendations available.")
        return
    build(books,vectors,mapping,ROOT/"data/intermediate/embedding_cache",args.batch,args.workers)


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
