"""Synchronous, read-only BookSearchEngine. Instantiate once per backend process."""
from collections import Counter
from contextvars import ContextVar
import logging
import os
import re
import unicodedata

import httpx
import numpy as np

from .catalog import load_catalog, path_of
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
    if phrase==title:
        return 1.
    if phrase in title:
        return .94
    if phrase in author or phrase in topic:
        return .70
    summary_score = .40 if phrase in summary else 0.
    if not pieces or len(pieces)==1 and pieces[0]==phrase:
        return summary_score
    hits = [.9 if p in title else .85 if p in author or p in topic else .35 if p in summary else 0.
            for p in pieces]
    if phrase.isascii() and not all(hits):
        return summary_score
    # Recognize a title explicitly mentioned in natural-language queries.
    mention = .84 if len(title)>=2 and title in phrase else 0.
    return max(mention,summary_score,.55*max(hits)+.35*sum(hits)/len(hits))


def card(book, score=None, reason=None):
    result = dict(book,tags=list(book["tags"]))
    if score is not None:
        result["match_score"] = round(max(0.,min(1.,float(score))),6)
    if reason is not None:
        result["reason"] = reason
    return result


class BookSearchEngine:
    def __init__(self, db_path: str = "data/library.db",
                 vectors_path: str = "data/book_vectors.npy",
                 book_id_map_path: str = "data/book_id_map.json") -> None:
        self._books,self._neighbors = load_catalog(db_path)
        self.book_count = len(self._books)
        self._fields = {
            i:(norm(b["title"]),norm(b["author"]),
               "|".join(map(norm,[b["category"],*b["tags"]])),norm(b["summary"]))
            for i,b in self._books.items()
        }
        self._titles = {x[0]:i for i,x in self._fields.items() if len(x[0])>=2}
        self._mode = ContextVar("book_search_mode",default="keyword")
        self.vectors_loaded = False
        self.vector_count = 0
        self._vectors, self._index = None, {}
        if not emb.api_key():
            log.warning("No EMBEDDING_API_KEY. Using local keyword/tag retrieval.")
            return
        if vectors_path==emb.VECTORS:
            vectors_path = os.getenv("VECTORS_PATH",emb.VECTORS)
        if book_id_map_path==emb.ID_MAP:
            book_id_map_path = os.getenv("BOOK_ID_MAP_PATH",emb.ID_MAP)
        try:
            emb.endpoint()
            self._vectors,self._index = emb.load_vectors(self._books,path_of(vectors_path),
                                                         path_of(book_id_map_path))
            self.vectors_loaded = True
            self.vector_count = len(self._index)
        except BAD_VECTOR as exc:
            log.warning("Vector index unavailable (%s). Using local retrieval.",type(exc).__name__)

    @property
    def mode_used(self):
        """Read immediately after search_books in the same request context."""
        return self._mode.get()

    def _query(self, text):
        if not self.vectors_loaded or not text.strip() or not emb.api_key():
            return None
        try:
            return emb.query_vector(text)
        except BAD_VECTOR as exc:
            log.warning("Query embedding unavailable (%s). Using local retrieval.",type(exc).__name__)
            return None

    def search_books(self, query: str = "", category: str | None = None,
                     tags: list[str] | None = None, author: str | None = None,
                     min_rating: float | None = None, top_k: int = 8,
                     mode: str = "hybrid") -> list[dict]:
        self._mode.set("keyword")
        if mode not in ("keyword","hybrid"):
            raise ValueError("mode must be keyword or hybrid")
        if top_k<=0:
            return []
        query = (query or "").strip()[:512]
        phrase, pieces = norm(query),terms(query)
        ref = None
        if "类似" in query or "像" in query or "一样" in query:
            ref = next((self._titles[t] for t in sorted(pieces,key=len,reverse=True)
                        if t in self._titles),None)
        if query and not phrase:
            return []
        author_key = norm(author or "")
        wanted = [norm(t) for t in (tags or []) if norm(t)]
        selected = [i for i,b in self._books.items()
                    if i!=ref and (not category or category==b["category"])
                    and (not author_key or author_key in self._fields[i][1])
                    and (min_rating is None or b["rating"]>=min_rating)]
        if wanted:
            selected = [i for i in selected if any(t in self._fields[i][2] for t in wanted)]
        if not selected:
            return []
        vec = self._query(query) if mode=="hybrid" else None
        cosine = self._vectors @ vec if vec is not None else None
        if cosine is not None:
            self._mode.set("hybrid")
        ranked = []
        for i in selected:
            b = self._books[i]
            kw = keyword(self._fields[i],phrase,pieces)
            if ref is not None and ref in self._neighbors:
                related = self._neighbors[ref].get(i,0.)
                if not related and kw<=.40:
                    kw = 0.
                elif related:
                    kw = max(kw,.55+.45*related)
            quality = b["weighted_score"]/10
            if cosine is None:
                if phrase and kw==0:
                    continue
                score = .75*kw+.25*quality
            else:
                score = .65*float(cosine[self._index[i]])+.25*kw+.10*quality
            ranked.append((score,b))
        ranked.sort(key=lambda x:(-x[0],-x[1]["rating_count"],x[1]["id"]))
        return [card(b,s) for s,b in ranked[:top_k]]

    def get_rankings(self, rank_type: str = "weighted", category: str | None = None,
                     limit: int = 20) -> list[dict]:
        keys = {"weighted":("weighted_score","rating_count"),"rating":("rating","rating_count"),
                "popular":("rating_count","rating")}
        if rank_type not in keys:
            raise ValueError("rank_type must be weighted, rating or popular")
        first,second = keys[rank_type]
        candidates = [b for b in self._books.values() if (not category or category==b["category"])
                      and (rank_type!="rating" or b["rating_count"]>=50)]
        candidates.sort(key=lambda b:(-b[first],-b[second],b["id"]))
        return [card(b) for b in candidates[:max(limit,0)]]

    def recommend_for_user(self, user_id: int, shelf_book_ids: list[int],
                           recent_queries: list[str], limit: int = 12,
                           exclude_ids: set[int] | None = None) -> dict:
        # Website IDs and historical readers are separate namespaces. No lookup
        # of a historical user's preferences using a website account ID.
        shelf = [i for i in dict.fromkeys(shelf_book_ids) if i in self._books]
        queries = list(dict.fromkeys(q.strip()[:200] for q in recent_queries if q.strip()))[:5]
        blocked = set(shelf) | set(exclude_ids or ())
        tags = Counter(t for i in shelf for t in self._books[i]["tags"])
        cats = Counter(self._books[i]["category"] for i in shelf)
        profile = dict(shelf_count=len(shelf),top_tags=[t for t,_ in tags.most_common(5)],
                       recent_queries=queries)
        if not shelf and not queries:
            ranked = self.get_rankings(limit=limit+len(blocked))
            picks = [card(b,b["weighted_score"]/10,"按评分和评价人数综合推荐")
                     for b in ranked if b["id"] not in blocked][:max(0,limit)]
            return dict(strategy="cold_start_popular",profile_summary=profile,books=picks)

        vec = None
        if self.vectors_loaded and emb.api_key():
            q = self._query(" ".join(queries))
            if shelf and (not queries or q is not None):
                s = self._vectors[[self._index[i] for i in shelf]].mean(axis=0)
                vec = s if q is None else .75*s+.25*q
            else:
                vec = q
        cosine = None
        if vec is not None and np.linalg.norm(vec)>1e-8:
            cosine = self._vectors @ (vec/np.linalg.norm(vec))
        hints = [(q,norm(q),terms(q)) for q in queries if norm(q)]
        links = {}
        if cosine is None:
            for seed in shelf:
                for i,score in self._neighbors.get(seed,{}).items():
                    if score>links.get(i,(0,None))[0]:
                        links[i] = score,seed
        ranked = []
        for i,b in self._books.items():
            if i in blocked:
                continue
            best = max(b["tags"],key=lambda t:tags[t],default=None)
            overlap = (.75*tags[best]+.25*cats[b["category"]])/max(1,len(shelf))
            quality = b["weighted_score"]/10
            kw, query = max(((keyword(self._fields[i],p,t),q) for q,p,t in hints),
                            key=lambda v:v[0],default=(0.,""))
            if cosine is not None:
                score = .70*float(cosine[self._index[i]])+.20*overlap+.10*quality
                reason = "与收藏书目的内容相近" if shelf else "与近期搜索主题相近"
                if tags[best]:
                    reason = f"匹配你的偏好标签「{best}」"
            else:
                similar,seed = links.get(i,(0.,None))
                content = .55*similar+.35*overlap
                score = .1*quality + (.6*content+.36*kw if shelf and hints else
                                      content if shelf else .9*kw)
                if kw and (not shelf or .36*kw>=.6*content):
                    reason = f"匹配近期搜索「{query[:30]}」"
                elif seed is not None:
                    reason = f"与收藏的《{self._books[seed]['title']}》内容相近"
                elif tags[best]:
                    reason = f"匹配你的偏好标签「{best}」"
                elif cats[b["category"]]:
                    reason = f"来自常读分类「{b['category']}」"
                else:
                    reason = "按评分和评价人数综合推荐"
            ranked.append((score,b,reason))
        ranked.sort(key=lambda x:(-x[0],-x[1]["rating_count"],x[1]["id"]))
        picks = [card(b,score,reason) for score,b,reason in ranked[:max(limit,0)]]
        return dict(strategy="hybrid_vector_tag" if cosine is not None else "tag_keyword",
                    profile_summary=profile,books=picks)
