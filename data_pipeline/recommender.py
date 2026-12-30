"""Synchronous, read-only BookSearchEngine. Instantiate once per backend process."""
from collections import Counter, OrderedDict, defaultdict
from contextvars import ContextVar
import logging
import os
import re
from threading import Lock
import unicodedata
from zipfile import BadZipFile

import httpx
import numpy as np

from .catalog import database_path, load_als, load_catalog, path_of, search_candidate_ids
from . import embedding as emb
from .detail_tags import DetailTagIndex, TAG_CANDIDATE_LIMIT, TAG_FILE, TAG_SHARE, TOPIC
from .recall import CandidateIndex


log = logging.getLogger(__name__)
BAD_VECTOR = (httpx.HTTPError, ValueError, TypeError, KeyError, OSError, EOFError, OverflowError)
FILLER = re.compile(r"有没有|我想|想看|想读|推荐|适合|一样|一些|一本|几本|关于|可以|什么|哪些|好看|喜欢|希望|最近|类似|那种|这种|最好|阅读|读书|给我|^像")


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
        self._books, self._sqlite_als = load_catalog(db_path)
        self.book_count = len(self._books)
        self._candidates = None
        candidates_path = self._db_path.with_name("recommend_candidates.npz")
        if candidates_path.is_file():
            try:
                self._candidates = CandidateIndex(candidates_path, self._books)
            except (OSError, ValueError, TypeError, KeyError, EOFError, BadZipFile) as exc:
                log.warning("Candidate artifact unavailable (%s). Using SQLite recommendations.",
                            type(exc).__name__)
        self.als_available = self._sqlite_als or self._candidates is not None
        self._detail_tags = None
        tags_path = self._db_path.with_name(TAG_FILE)
        if tags_path.is_file():
            try:
                self._detail_tags = DetailTagIndex(tags_path, self._books)
            except (OSError, ValueError, TypeError, KeyError) as exc:
                log.warning("Detail tags unavailable (%s). Using category preferences.", type(exc).__name__)
        self._fields = {i: tuple(norm(book[key]) for key in ("title", "author", "category", "summary"))
                        for i, book in self._books.items()}
        self._categories = defaultdict(set)
        self._titles = defaultdict(set)
        self._edition_keys = {}
        for i, book in self._books.items():
            self._categories[norm(book["category"])].add(i)
            self._titles[self._fields[i][0]].add(i)
            # Allow edition-free searches, e.g. 三国演义（全二册）.
            base = re.sub(r"[（(][^()（）]*(?:册|版)[）)]\s*$", "", book["title"])
            self._titles[norm(base)].add(i)
            # Collapse explicit edition suffixes only with a matching author.
            # Preserve volume numbers and sequels when rotating the homepage.
            title = re.sub(r"[（(][^()（）]*版[）)]\s*$", "", book["title"])
            author = norm(re.sub(r"^\[[^\]]{1,6}\]\s*", "", book["author"] or ""))
            self._edition_keys[i] = (norm(title), author) if author else i
        self._topics = {norm(t): t for t in self._detail_tags.by_standard} if self._detail_tags else {}
        self._mode = ContextVar("book_search_mode", default="keyword")
        self._query_cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._query_cache_lock = Lock()
        self._query_cache_size = 128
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
        key = " ".join(text.split())[:emb.MAX_INPUT_CHARS]
        if not key:
            return None
        with self._query_cache_lock:
            cached = self._query_cache.get(key)
            if cached is not None:
                self._query_cache.move_to_end(key)
                return cached
        try:
            vec = emb.query_vector(key)
        except BAD_VECTOR as exc:
            log.warning("Query embedding unavailable (%s). Using local retrieval.", type(exc).__name__)
            return None
        if vec is not None:
            with self._query_cache_lock:
                self._query_cache[key] = vec
                self._query_cache.move_to_end(key)
                while len(self._query_cache) > self._query_cache_size:
                    self._query_cache.popitem(last=False)
        return vec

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

    def _title_matches(self, query, shelf):
        if query in self._titles:
            return self._titles[query]
        # A shortened title is strong evidence only when it identifies a unique
        # saved book. Never expand arbitrary fragments or ambiguous prefixes.
        if len(query) >= 3 and any(self._fields[i][0].startswith(query) for i in shelf):
            matches = {i for i, fields in self._fields.items() if fields[0].startswith(query)}
            if len(matches) == 1:
                return matches
        return set()

    def _confirmed_focus(self, shelf, latest_query):
        """Only promote a concrete search intent independently supported by the shelf."""
        query = norm(latest_query)
        tags = self._detail_tags
        if not query:
            return "", set()
        if query not in self._titles and query not in self._categories and query not in self._topics:
            query = re.sub(r"^(?:请|帮我|给我|我想看|想看|推荐|一些|几本|关于)+", "", query)
            if query not in self._titles and not (tags and query in tags.by_tag):
                query = re.sub(r"(?:类的|的|类)?(?:书籍|图书|书)$|类$", "", query)
            if query.endswith("小说") and query not in self._categories and query not in self._topics:
                base = query[:-2]
                if base in self._categories or (tags and query not in tags.by_tag and tags.query_topic(base)[1]):
                    query = base
        if query in self._categories:
            ids = self._categories[query]
            label = self._books[next(iter(ids))]["category"]
        elif not tags:
            return "", set()
        elif query in self._topics:
            label = self._topics[query]
            ids = tags.by_standard[label]
        else:
            label, ids = tags.query_topic(query)
            titles = self._title_matches(query, shelf)
            if titles:
                # A subject may also be a book title (JavaScript, 机器学习).
                # Prefer the explicit term over incidental themes in that book.
                saved = titles.intersection(shelf)
                if len(ids) > 1:
                    ids = set(ids) | titles
                else:
                    labels = {tags.title_topic(i, self._fields[i][0]) for i in saved or titles}
                    if len(labels) != 1:
                        return "", set()
                    label = labels.pop()
                    ids = tags.by_standard.get(label, ())
        pool = set(ids)
        return (label, pool) if not pool.isdisjoint(shelf) else ("", set())

    def _shelf_interests(self, shelf):
        """Give each saved book one vote, regardless of how many tags it has."""
        votes, pools = Counter(), {}
        tags = self._detail_tags
        for i in shelf:
            topic = tags.title_topic(i, self._fields[i][0]) if tags else ""
            label = topic or self._books[i]["category"]
            votes[label] += 1
            if label not in pools:
                pools[label] = set(tags.by_standard[topic]) if topic else self._categories[norm(label)]
        return votes, pools

    @staticmethod
    def _mix_refresh(ranked, limit, votes, pools, shown, has_history, categories, detail_scores):
        """Interleave shelf interests with discoveries from the original fusion ranking."""
        size = min(limit, len(ranked))
        if size <= 0:
            return []
        # Readers with a trained profile get more slots from their rating history.
        budget = (size * (1 if has_history else 2) + 2) // 3
        exposure = {t: len(ids & shown) / size for t, ids in pools.items()}
        queues = {}
        for topic, ids in pools.items():
            matches = [row for row in reversed(ranked) if row[2]["id"] in ids]
            if matches:
                queues[topic] = matches
        selected, used = [], set()
        while queues and len(selected) < budget:
            # Prefer frequent interests that haven't already filled previous batches.
            topic = max(queues, key=lambda t: (votes[t] / (1 + exposure[t]), queues[t][-1][0], t))
            row = queues[topic].pop()
            if not queues[topic]:
                del queues[topic]
            score, kw, book, _ = row
            if book["id"] in used:
                continue
            used.add(book["id"])
            exposure[topic] += 1
            selected.append((score, kw, book, f"根据你的书架推荐「{topic}」相关作品"))

        # Explore adjacent interests without forcing weak matches from the long tail.
        if not selected:
            return ranked[:size]
        remaining = [r for r in ranked if r[2]["id"] not in used]
        window = remaining[:2 * size]
        if not has_history:
            familiar = set().union(*pools.values())

            def discovery_order(row):
                book = row[2]
                related = book["id"] in detail_scores or book["category"] in categories
                return (not related, book["id"] in familiar)

            window.sort(key=discovery_order)
        discoveries = iter(window)
        # Space the shelf picks evenly, filling gaps from the fusion ranking.
        slots = {n * size // len(selected): row for n, row in enumerate(selected)}
        return [slots[j] if j in slots else next(discoveries) for j in range(size)]

    def recommend_for_user(
        self,
        user_id: int,
        dataset_user_id: int | None,
        shelf_book_ids: list[int],
        recent_queries: list[str],
        limit: int = 12,
        exclude_ids: set[int] | None = None,
    ) -> dict:
        excluded = set(exclude_ids or ())
        blocked = set(shelf_book_ids) | excluded
        shelf = [i for i in dict.fromkeys(shelf_book_ids) if i in self._books]
        queries = [q.strip() for q in recent_queries if q.strip()][:5]
        # The homepage sends previously displayed IDs. Offline evaluation instead
        # excludes the entire training history, including the shelf, on its first page.
        shown = (excluded & self._books.keys()) - set(shelf)
        refresh = bool(shown and shelf and (queries or not excluded.issuperset(shelf)))
        # A first page can already have a varied shelf. Treat its latest confirmed
        # search as one extra vote rather than a filter on the entire ranking.
        votes, pools = Counter(), {}
        if refresh or (dataset_user_id is None and not excluded and len(shelf) > 1):
            votes, pools = self._shelf_interests(shelf)
        mix_interests = refresh or len(pools) > 1
        if mix_interests:
            seen_works = {self._edition_keys[i] for i in shown.union(shelf)}
            blocked.update(i for i, key in self._edition_keys.items() if key in seen_works)
        categories = Counter(self._books[i]["category"] for i in shelf)
        implicit, coread = self._candidates.for_user(dataset_user_id, shelf) if self._candidates else ({}, {})
        als = load_als(self._db_path, dataset_user_id) if (
            self._sqlite_als and not implicit and dataset_user_id is not None
        ) else {}
        has_offline_als = bool(implicit or als)
        folded = self._candidates.fold_in(shelf, blocked) if (
            self._candidates is not None and not has_offline_als and shelf
        ) else {}
        implicit = implicit or folded
        has_als = has_offline_als or bool(folded)
        profile = dict(shelf_count=len(shelf), top_categories=[c for c,_ in categories.most_common(5)],
                       recent_queries=queries, has_als_profile=has_offline_als)
        if not has_als and not shelf and not queries:
            books = [card(b, b["weighted_score"] / 5, "按加权星级推荐")
                     for b in self.get_rankings(limit=max(limit, 0) + len(blocked)) if b["id"] not in blocked]
            return dict(strategy="cold_start_popular", profile_summary=profile, books=books[:max(limit, 0)])

        similarity, semantic_reason = self._interest(shelf, queries)
        if has_als and similarity is not None:
            strategy, weights = "als_vector_hybrid", (.45, .35, .12, .08)
        elif similarity is not None:
            strategy, weights = "vector_category", (0, .68, .20, .12)
        elif has_als:
            strategy, weights = "als_only", (.60, 0, .25, .15)
        else:
            strategy, weights = "category_keyword", (0, 0, .65, .35)

        hints = [(query, norm(query), terms(query)) for query in queries]
        recalled = (implicit.keys() | coread.keys()) - blocked
        detail_scores = self._detail_tags.scores(shelf, queries) if self._detail_tags else {}
        if recalled and not has_offline_als and detail_scores:
            # A small shelf-only co-reading pool may omit books with the requested tags.
            extra = sorted((i for i in detail_scores if i not in blocked and i not in recalled),
                           key=lambda i: (-detail_scores[i][0], -self._books[i]["weighted_score"], i))
            recalled.update(extra[:TAG_CANDIDATE_LIMIT])
        focus_label, focus_ids = "", set()
        if not refresh and dataset_user_id is None and shelf and queries:
            focus_label, focus_ids = self._confirmed_focus(shelf, queries[0])
            if mix_interests and focus_ids:
                votes[focus_label] += 1
                pools[focus_label] = focus_ids
                focus_ids = set()
            else:
                recalled.update(focus_ids - blocked)
        if mix_interests:
            for ids in pools.values():
                recalled.update(ids - blocked)
        candidates = sorted(recalled) if len(recalled) >= max(limit, 1) else self._books
        tag_share = TAG_SHARE if any(i in detail_scores and i not in blocked for i in candidates) else 0.
        ranked = []
        for book_id in candidates:
            if book_id in blocked:
                continue
            book = self._books[book_id]
            predicted = als.get(book_id, 0)
            implicit_score, coread_score = implicit.get(book_id, 0), coread.get(book_id, 0)
            if implicit and coread:
                collaborative = .2 * implicit_score + .8 * coread_score
            elif implicit:
                collaborative = implicit_score
            elif coread and has_als:
                collaborative = coread_score
            else:
                collaborative = predicted / 5
            semantic = float(similarity[self._index[book_id]]) if similarity is not None else 0
            preference = categories[book["category"]] / max(1, len(shelf))
            detail, tag = detail_scores.get(book_id, (0., ""))
            contributions = (
                weights[0] * collaborative, weights[1] * semantic,
                weights[2] * (1 - tag_share) * preference, weights[2] * tag_share * detail,
                weights[3] * book["weighted_score"] / 5,
            )
            kw, hint = max(((keyword(self._fields[book_id], phrase, parts), query)
                            for query, phrase, parts in hints), default=(0., ""))
            reason = "按加权星级推荐"
            evidence = max(range(4), key=contributions.__getitem__)
            if contributions[evidence] > 0:
                if evidence == 0:
                    if coread_score and .8 * coread_score >= .2 * implicit_score:
                        reason = "与你有相似阅读记录的读者也常读"
                    elif implicit_score:
                        reason = "ALS 根据你收藏的图书推荐" if folded else "ALS 根据你的历史评分推荐"
                    else:
                        reason = f"ALS 预测你可能会给 {predicted:.1f} 星"
                elif evidence == 1:
                    reason = semantic_reason
                elif evidence == 2:
                    reason = f"匹配你常读的类目「{book['category']}」"
                else:
                    reason = f"匹配你的主题偏好「{tag}」"
            elif kw > 0:
                reason = f"匹配近期搜索「{hint[:30]}」"
            if book_id in focus_ids:
                reason = f"匹配你搜索和收藏的主题「{focus_label}」"
            ranked.append((sum(contributions), kw, book, reason))
        # Only single-interest shelves use a hard first-page priority.
        ranked.sort(key=lambda row: (row[2]["id"] not in focus_ids, -row[0], -row[1],
                                     -row[2]["rating_count"], row[2]["id"]))
        if mix_interests:
            distinct = {}
            for row in ranked:
                distinct.setdefault(self._edition_keys[row[2]["id"]], row)
            ranked = self._mix_refresh(list(distinct.values()), limit, votes, pools, shown, has_offline_als,
                                       categories, detail_scores)
        return dict(strategy=strategy, profile_summary=profile,
                    books=[card(book, score, reason) for score, _, book, reason in ranked[:max(limit, 0)]])
