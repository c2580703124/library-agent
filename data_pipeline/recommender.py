"""Synchronous, read-only BookSearchEngine. Instantiate once per backend process."""
from collections import Counter
from contextvars import ContextVar
import logging
import os
import re
import unicodedata

import httpx
import numpy as np

from .catalog import database_path, load_als, load_catalog, path_of, search_candidate_ids
from . import embedding as emb


log = logging.getLogger(__name__)
BAD_VECTOR = (httpx.HTTPError, ValueError, TypeError, KeyError, OSError, EOFError, OverflowError)
FILLER = re.compile(r"有没有|我想|想看|想读|推荐|适合|一样|一些|一本|几本|关于|可以|什么|哪些|好看|喜欢|希望|最近|类似|那种|这种|最好|阅读|读书|给我|^像")
TOPIC = re.compile(r"科幻|奇幻|武侠|推理|悬疑|言情|历史|冒险|编程|心理|投资|文学|哲学|经济|传记")


def norm(value):
    return re.sub(r"[^\w+#]+|_", "", unicodedata.normalize("NFKC",value).casefold())


def terms(query):
    """Extract short Chinese phrases and English words without an online tokenizer."""
    text = unicodedata.normalize("NFKC",query).casefold()
    if FILLER.search(text):
        text = FILLER.sub(" ",text).replace("的"," ")
    parts = re.findall(r"[\u3400-\u9fff]+|[a-z0-9+#]+",text)
    parts = [p[:-1] if len(p)>2 and p.endswith("书") else p for p in parts]
    for p in tuple(parts):
        if p.endswith(("小说","读物","书籍","故事","类")):
            parts.extend(TOPIC.findall(p))
    return tuple(dict.fromkeys(t for t in parts if len(t)>1))[:32]


def keyword(fields, phrase, pieces):
    title, author, topic, summary = fields
    if not phrase:
        return 0.

    if phrase in title:
        return 1.
    if phrase in author or phrase in topic:
        return .7
    summary_score = .4 if phrase in summary else 0.
    hits = [1. if p in title else .7 if p in author or p in topic else .4 if p in summary else 0.
            for p in pieces]
    if not hits or (phrase.isascii() and not all(hits)):
        return summary_score
    return max(summary_score, sum(hits) / len(hits))


def card(book, score=None, reason=None):
    result = dict(book)
    if score is not None:
        result["match_score"] = round(float(np.clip(score, 0, 1)), 6)
    if reason is not None:
        result["reason"] = reason
    return result


class BookSearchEngine:
    def __init__(
        self,
        db_path: str = "data/library.db",
        vectors_path: str = "data/book_vectors.npy",
        book_id_map_path: str = "data/book_id_map.json",
    ) -> None:
        self._db_path = database_path(db_path)
        self._books, self.als_available = load_catalog(db_path)
        self.book_count = len(self._books)
        self._fields = {i: tuple(norm(book[key]) for key in ("title", "author", "category", "summary"))
                        for i, book in self._books.items()}
        self._mode = ContextVar("book_search_mode", default="keyword")
        self.vectors_loaded = False
        self.vector_count = 0
        self._vectors, self._index = None, {}
        if not emb.api_key():
            log.warning("No EMBEDDING_API_KEY. Using keyword and category recommendations.")
            return
        if vectors_path == emb.VECTORS:
            vectors_path = os.getenv("VECTORS_PATH", emb.VECTORS)
        if book_id_map_path == emb.ID_MAP:
            book_id_map_path = os.getenv("BOOK_ID_MAP_PATH", emb.ID_MAP)
        try:
            emb.endpoint()
            self._vectors, self._index = emb.load_vectors(self._books, path_of(vectors_path),
                                                          path_of(book_id_map_path))
        except BAD_VECTOR as exc:
            log.warning("Vector index unavailable (%s). Using local retrieval.", type(exc).__name__)
            return
        self.vectors_loaded = True
        self.vector_count = len(self._index)

    @property
    def mode_used(self):
        return self._mode.get()

    def _query(self, text):
        if not self.vectors_loaded or not text.strip() or not emb.api_key():
            return None
        try:
            return emb.query_vector(text)
        except BAD_VECTOR as exc:
            log.warning("Query embedding unavailable (%s). Using local retrieval.", type(exc).__name__)
            return None

    def _interest(self, shelf, queries):
        if not self.vectors_loaded:
            return None, None
        query_vector = self._query(" ".join(queries))
        vector = query_vector
        reason = "与你近期搜索的主题相近"
        positions = [self._index[i] for i in shelf if i in self._index]
        if positions:
            shelf_vector = self._vectors[positions].mean(axis=0)
            if query_vector is None:
                vector = shelf_vector
                reason = "与你的书架主题相近"
            else:
                vector = .75 * shelf_vector + .25 * query_vector
                reason = "与你的书架和近期搜索主题相近"
        if vector is None:
            return None, None
        magnitude = np.linalg.norm(vector)
        if magnitude <= 1e-8:
            return None, None
        return np.clip(self._vectors @ (vector / magnitude), 0, 1), reason

    def search_books(
        self,
        query: str = "",
        category: str | None = None,
        author: str | None = None,
        min_rating: float | None = None,
        top_k: int = 8,
        mode: str = "hybrid",
    ) -> list[dict]:
        self._mode.set("keyword")
        if mode not in ("hybrid", "keyword"):
            raise ValueError("mode must be hybrid or keyword")
        if top_k <= 0:
            return []
        phrase, pieces = norm(query), terms(query)
        ids = search_candidate_ids(self._db_path, category, author, min_rating)
        candidates = [self._books[book_id] for book_id in ids if book_id in self._books]
        if not candidates:
            return []
        vector = self._query(query) if mode == "hybrid" and phrase else None
        similarity = np.clip(self._vectors @ vector, 0, 1) if vector is not None else None
        if similarity is not None:
            self._mode.set("hybrid")
        ranked = []
        for book in candidates:
            i = book["id"]
            kw = keyword(self._fields[i], phrase, pieces)
            quality = book["weighted_score"] / 5
            if similarity is not None:
                score = .65 * similarity[self._index[i]] + .25 * kw + .10 * quality
            else:
                if phrase and kw == 0:
                    continue
                score = .75 * kw + .25 * quality
            ranked.append((score, book))
        ranked.sort(key=lambda pair: (-pair[0], -pair[1]["rating_count"], pair[1]["id"]))
        return [card(book, score) for score, book in ranked[:top_k]]

    def get_rankings(
        self,
        rank_type: str = "weighted",
        category: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        keys = {
            "weighted": ("weighted_score", "rating_count"),
            "rating": ("rating", "rating_count"),
            "popular": ("rating_count", "rating"),
        }
        if rank_type not in keys:
            raise ValueError("Unknown ranking type")
        primary, secondary = keys[rank_type]
        candidates = [book for book in self._books.values() if not category or book["category"] == category]
        if rank_type == "rating":
            candidates = [book for book in candidates if book["rating_count"] >= 15]
        candidates.sort(key=lambda b: (-b[primary], -b[secondary], b["id"]))
        return [card(book) for book in candidates[:max(limit, 0)]]

    def recommend_for_user(
        self,
        user_id: int,
        dataset_user_id: int | None,
        shelf_book_ids: list[int],
        recent_queries: list[str],
        limit: int = 12,
        exclude_ids: set[int] | None = None,
    ) -> dict:
        blocked = set(shelf_book_ids) | set(exclude_ids or ())
        shelf = [i for i in dict.fromkeys(shelf_book_ids) if i in self._books]
        queries = [q.strip() for q in recent_queries if q.strip()][:5]
        categories = Counter(self._books[i]["category"] for i in shelf)
        als = load_als(self._db_path, dataset_user_id) if self.als_available and dataset_user_id is not None else {}
        profile = dict(shelf_count=len(shelf), top_categories=[c for c,_ in categories.most_common(5)],
                       recent_queries=queries, has_als_profile=bool(als))
        if not als and not shelf and not queries:
            books = [card(b, b["weighted_score"] / 5, "按加权星级推荐")
                     for b in self.get_rankings(limit=max(limit, 0) + len(blocked)) if b["id"] not in blocked]
            return dict(strategy="cold_start_popular", profile_summary=profile, books=books[:max(limit, 0)])

        similarity, semantic_reason = self._interest(shelf, queries)
        if als and similarity is not None:
            strategy, weights = "als_vector_hybrid", (.45, .35, .12, .08)
        elif similarity is not None:
            strategy, weights = "vector_category", (0, .68, .20, .12)
        elif als:
            strategy, weights = "als_only", (.60, 0, .25, .15)
        else:
            strategy, weights = "category_keyword", (0, 0, .65, .35)

        hints = [(query, norm(query), terms(query)) for query in queries]
        ranked = []
        for book in self._books.values():
            book_id = book["id"]
            if book_id in blocked:
                continue
            predicted = als.get(book_id, 0)
            semantic = float(similarity[self._index[book_id]]) if similarity is not None else 0
            preference = categories[book["category"]] / max(1, len(shelf))
            components = (predicted / 5, semantic, preference, book["weighted_score"] / 5)
            contributions = [weight * value for weight, value in zip(weights, components)]
            kw, hint = max(((keyword(self._fields[book_id], phrase, parts), query)
                            for query, phrase, parts in hints), default=(0., ""))
            reason = "按加权星级推荐"
            evidence = max(range(3), key=contributions.__getitem__)
            if contributions[evidence] > 0:
                if evidence == 0:
                    reason = f"ALS 预测你可能会给 {predicted:.1f} 星"
                elif evidence == 1:
                    reason = semantic_reason
                else:
                    reason = f"匹配你常读的类目「{book['category']}」"
            elif kw > 0:
                reason = f"匹配近期搜索「{hint[:30]}」"
            ranked.append((sum(contributions), kw, book, reason))
        ranked.sort(key=lambda row: (-row[0], -row[1], -row[2]["rating_count"], row[2]["id"]))
        return dict(strategy=strategy, profile_summary=profile,
                    books=[card(book, score, reason) for score, _, book, reason in ranked[:max(limit, 0)]])
