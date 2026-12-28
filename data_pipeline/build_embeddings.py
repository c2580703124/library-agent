"""python -m data_pipeline.build_embeddings [--check]"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import numpy as np

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from data_pipeline.catalog import ROOT, load_catalog, path_of
from data_pipeline import embedding as emb


def fetch(client, texts):
    for attempt in range(5):
        delay = 2**attempt
        try:
            return emb.embed(client,texts,timeout=60)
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


def build(books, vectors, mapping, cache, batch=32, previous=None):
    if not emb.api_key():
        raise ValueError("缺少 EMBEDDING_API_KEY，未请求外部服务，原有文件保持不变。")
    emb.endpoint()
    ids = sorted(books)
    reusable = {}
    if previous is not None:
        if not vectors.with_suffix(".meta.json").is_file():
            raise ValueError("Previous index has no fingerprint")
        matrix, index = emb.load_vectors(previous, vectors, mapping)
        reusable = {i:matrix[index[i]] for i in ids if i in previous and
                    emb.book_text(books[i]) == emb.book_text(previous[i])}
        print("Reusing verified vectors:",len(reusable),flush=True)
    cache.mkdir(exist_ok=True,parents=True)
    batches = []
    with httpx.Client() as client:
        for start in range(0,len(ids),batch):
            group = ids[start:start+batch]
            path = cache / (emb.fingerprint(books,group)+".npy")
            try:
                arr = emb.normalize(np.load(path,allow_pickle=False),len(group))
            except (OSError,ValueError,EOFError):
                changed = [i for i in group if i not in reusable]
                values = dict(reusable)
                if changed:
                    values.update(zip(changed,fetch(client,[emb.book_text(books[i]) for i in changed]),strict=True))
                arr = np.stack([values[i] for i in group])
                tmp = path.with_suffix(".tmp.npy")
                np.save(tmp,arr,allow_pickle=False)
                tmp.replace(path)
                time.sleep(.4)
            batches.append(arr)
            print(f"{start+len(group)}/{len(ids)}",flush=True)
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


def main():
    parser = argparse.ArgumentParser(description="Build SiliconFlow BGE book embeddings")
    parser.add_argument("--check",action="store_true",help="Inspect inputs without API calls")
    parser.add_argument("--reuse-published",action="store_true",
                        help="Reuse matching old vectors from mysql_published before --apply")
    parser.add_argument("--batch",type=int,default=32,choices=range(1,65),metavar="1..64")
    args = parser.parse_args()
    books,_ = load_catalog()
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
    previous = None
    if args.reuse_published:
        with (ROOT/"data/intermediate/mysql_published.jsonl").open(encoding="utf8") as f:
            previous = {r["id"]:r for r in map(json.loads,f)}
    build(books,vectors,mapping,ROOT/"data/intermediate/embedding_cache",args.batch,previous)


if __name__=="__main__":
    try:
        main()
    except (ValueError,RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
