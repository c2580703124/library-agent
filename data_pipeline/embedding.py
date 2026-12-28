"""Shared encoding, validation and ID alignment for online and offline use."""
import hashlib
import json
import os
from pathlib import Path

import httpx
import numpy as np

from shared.constants import EMBEDDING_DIM

MODEL = "BAAI/bge-large-zh-v1.5"
BASE = "https://api.siliconflow.cn/v1"
VECTORS = "data/book_vectors.npy"
ID_MAP = "data/book_id_map.json"
MAX_INPUT_CHARS = 440


def api_key():
    value = os.getenv("EMBEDDING_API_KEY", "").strip()
    return "" if value.startswith("your_") else value


def endpoint():
    base = os.getenv("EMBEDDING_BASE_URL",BASE).rstrip("/")
    model = os.getenv("EMBEDDING_MODEL",MODEL)
    if base != BASE or model != MODEL:
        raise ValueError("EMBEDDING_BASE_URL or EMBEDDING_MODEL differs from the shared contract")
    return base+"/embeddings"


def book_text(b):
    return (f"书名：{b['title']} | 作者：{b['author']} | 分类：{b['category']} | "
            f"简介：{b['summary']}")[:MAX_INPUT_CHARS]


def fingerprint(books, ids):
    raw = json.dumps([MODEL,[(i,book_text(books[i])) for i in ids]],ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def normalize(matrix, count):
    arr = np.asarray(matrix,dtype=np.float32)
    if arr.shape!=(count,EMBEDDING_DIM) or not np.isfinite(arr).all():
        raise ValueError("Invalid embedding shape or values")
    norms = np.linalg.norm(arr,axis=1,keepdims=True)
    if not np.isfinite(norms).all() or (norms<1e-8).any():
        raise ValueError("Invalid embedding norm")
    return arr / norms


def embed(client, texts, timeout=8.0):
    token = api_key()
    if not token:
        raise ValueError("Missing EMBEDDING_API_KEY")
    res = client.post(endpoint(),headers={"Authorization":"Bearer "+token},
                      json={"model":MODEL, "input":texts, "encoding_format":"float"}, timeout=timeout)
    res.raise_for_status()
    body = res.json()
    if not isinstance(body,dict) or body.get("model",MODEL)!=MODEL:
        raise ValueError("Unexpected model in embedding response")
    data = body["data"]
    if not isinstance(data,list) or any(not isinstance(x,dict) or type(x.get("index")) is not int for x in data):
        raise ValueError("Invalid embedding records")
    data.sort(key=lambda x:x["index"])
    if [x["index"] for x in data]!=list(range(len(texts))):
        raise ValueError("Embedding response has missing or duplicate indices")
    return normalize([x["embedding"] for x in data],len(texts))


def query_vector(text):
    with httpx.Client() as client:
        return embed(client,[text[:MAX_INPUT_CHARS]])[0]


def load_vectors(books, vectors_path, id_path):
    path = Path(vectors_path)
    ids = json.loads(Path(id_path).read_text(encoding="utf8"))
    if (not isinstance(ids,list) or len(ids)!=len(books) or any(type(i) is not int for i in ids)
            or set(ids)!=set(books)):
        raise ValueError("Vector ID map does not match books.id")
    meta = path.with_suffix(".meta.json")
    if meta.exists():
        info = json.loads(meta.read_text(encoding="utf8"))
        if (info["model"]!=MODEL or info["catalog"]!=fingerprint(books,ids)
                or info["sha256"]!=hashlib.sha256(path.read_bytes()).hexdigest()):
            raise ValueError("Catalog or vectors changed; rebuild embeddings")
    arr = normalize(np.load(path,allow_pickle=False),len(ids))
    return arr, {bid:i for i,bid in enumerate(ids)}
