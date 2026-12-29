"""A/B 模块尚未合入时的轻量降级桩（严格匹配 docs/03 签名与 docs/02 响应格式）。"""

from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any, Callable

from backend.db import (
    get_connection,
    has_als_recommendations,
    row_to_book_card,
)
from shared.constants import BOOK_CATEGORIES

logger = logging.getLogger(__name__)

_CN_NUM_MAP = {
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}

_VAGUE_PATTERNS = ("随便", "不知道", "推荐几本", "有什么好看", "有意思的书", "想看书", "推荐书")
_SHELF_ACTION_KEYWORDS = ("书架", "收藏", "加入", "添加")


class FallbackBookSearchEngine:
    """当 data_pipeline.recommender 尚未合入时使用的 SQLite 降级检索引擎。"""

    def __init__(
        self,
        db_path: str = "data/library.db",
        vectors_path: str = "data/book_vectors.npy",
        book_id_map_path: str = "data/book_id_map.json",
    ) -> None:
        self.db_path = db_path
        self.vectors_path = vectors_path
        self.book_id_map_path = book_id_map_path
        self.vectors_loaded = False
        self.vector_count = 0
        self.als_available = False
        try:
            self.als_available = has_als_recommendations(db_path)
        except Exception:
            self.als_available = False

    def search_books(
        self,
        query: str = "",
        category: str | None = None,
        author: str | None = None,
        min_rating: float | None = None,
        top_k: int = 8,
        mode: str = "hybrid",
    ) -> list[dict[str, Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if category:
            conditions.append("category = ?")
            params.append(category.strip())
        if author:
            conditions.append("author LIKE ?")
            params.append(f"%{author.strip()}%")
        if min_rating is not None:
            conditions.append("rating >= ?")
            params.append(float(min_rating))

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM books {where_sql} ORDER BY weighted_score DESC, rating_count DESC"

        conn = get_connection(self.db_path)
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        clean_q = (query or "").strip()
        if not clean_q:
            return [
                row_to_book_card(
                    r,
                    match_score=round(float(r["weighted_score"] or 0.0) / 5.0, 4),
                )
                for r in rows[:top_k]
            ]

        q_lower = clean_q.lower()
        tokens = [t for t in re.split(r"[\s,，。；;、/]+", q_lower) if t]
        if q_lower not in tokens:
            tokens.append(q_lower)

        scored: list[tuple[float, Any]] = []
        for r in rows:
            title = (r["title"] or "").lower()
            auth = (r["author"] or "").lower()
            cat = (r["category"] or "").lower()
            summary = (r["summary"] or "").lower()

            kw_score = 0.0
            for tok in tokens:
                if tok in title:
                    kw_score = max(kw_score, 1.0)
                if tok in auth or tok in cat:
                    kw_score = max(kw_score, 0.7)
                if tok in summary:
                    kw_score = max(kw_score, 0.4)

            if kw_score <= 0.0:
                continue
            final_score = 0.75 * kw_score + 0.25 * (float(r["weighted_score"] or 0.0) / 5.0)
            scored.append((final_score, r))

        scored.sort(key=lambda item: (-item[0], -float(item[1]["weighted_score"] or 0.0)))
        return [
            row_to_book_card(r, match_score=round(score, 4))
            for score, r in scored[:top_k]
        ]

    def recommend_for_user(
        self,
        user_id: int,
        dataset_user_id: int | None,
        shelf_book_ids: list[int],
        recent_queries: list[str],
        limit: int = 12,
        exclude_ids: set[int] | None = None,
    ) -> dict[str, Any]:
        excluded = set(shelf_book_ids or []) | set(exclude_ids or set())
        conn = get_connection(self.db_path)
        try:
            shelf_categories: list[str] = []
            if shelf_book_ids:
                placeholders = ",".join("?" for _ in shelf_book_ids)
                cat_rows = conn.execute(
                    f"SELECT category FROM books WHERE id IN ({placeholders})",
                    list(shelf_book_ids),
                ).fetchall()
                shelf_categories = [r["category"] for r in cat_rows if r["category"]]
            cat_counter = Counter(shelf_categories)
            top_categories = [cat for cat, _ in cat_counter.most_common(5)]

            als_map: dict[int, float] = {}
            if dataset_user_id is not None:
                als_rows = conn.execute(
                    "SELECT book_id, predicted_star FROM als_recommendations WHERE dataset_user_id = ? ORDER BY rank_pos ASC",
                    (dataset_user_id,),
                ).fetchall()
                for ar in als_rows:
                    als_map[int(ar["book_id"])] = float(ar["predicted_star"] or 0.0)

            has_als = bool(als_map)
            self.als_available = self.als_available or has_als
            all_rows = conn.execute(
                "SELECT * FROM books ORDER BY weighted_score DESC, rating_count DESC"
            ).fetchall()
        finally:
            conn.close()

        candidates = [r for r in all_rows if int(r["id"]) not in excluded]
        profile_summary = {
            "shelf_count": len(shelf_book_ids or []),
            "top_categories": top_categories,
            "recent_queries": list(recent_queries or [])[:5],
            "has_als_profile": has_als,
        }

        if not has_als and not shelf_book_ids and not recent_queries:
            books = [
                row_to_book_card(
                    r,
                    match_score=round(float(r["weighted_score"] or 0.0) / 5.0, 4),
                    reason=f"全馆加权高分推荐（{float(r['weighted_score'] or 0.0):.2f} ★）",
                )
                for r in candidates[:limit]
            ]
            return {
                "strategy": "cold_start_popular",
                "profile_summary": profile_summary,
                "books": books,
            }

        total_shelf_cats = sum(cat_counter.values()) or 1
        scored: list[tuple[float, Any, str]] = []

        if has_als:
            strategy = "als_only"
            for r in candidates:
                bid = int(r["id"])
                pred_star = als_map.get(bid)
                als_score = min(max((pred_star or 0.0) / 5.0, 0.0), 1.0)
                cat_score = cat_counter.get(r["category"], 0) / total_shelf_cats if cat_counter else 0.0
                w_norm = float(r["weighted_score"] or 0.0) / 5.0
                final = 0.60 * als_score + 0.25 * cat_score + 0.15 * w_norm
                if pred_star is not None:
                    reason = f"PySpark ALS 预测星级 {pred_star:.1f} ★（降级模式）"
                elif r["category"] in cat_counter:
                    reason = f"匹配你常读类目「{r['category']}」（降级模式）"
                else:
                    reason = f"全馆高口碑「{r['category']}」佳作"
                scored.append((final, r, reason))
        else:
            strategy = "category_keyword"
            query_tokens = [q.lower() for q in (recent_queries or []) if q and q.strip()]
            for r in candidates:
                cat_score = cat_counter.get(r["category"], 0) / total_shelf_cats if cat_counter else 0.0
                w_norm = float(r["weighted_score"] or 0.0) / 5.0
                text = f"{r['title']} {r['author']} {r['summary']}".lower()
                q_hit = next((q for q in query_tokens if q in text), None)
                kw_bonus = 0.15 if q_hit else 0.0
                final = min(0.65 * cat_score + 0.35 * w_norm + kw_bonus, 1.0)
                if q_hit:
                    reason = f"契合你近期关注的「{q_hit}」（降级模式）"
                elif r["category"] in cat_counter:
                    reason = f"匹配你常读类目「{r['category']}」（降级模式）"
                else:
                    reason = f"全馆加权高分推荐（{float(r['weighted_score'] or 0.0):.2f} ★）"
                scored.append((final, r, reason))

        scored.sort(key=lambda item: (-item[0], -float(item[1]["weighted_score"] or 0.0)))
        books = [
            row_to_book_card(r, match_score=round(score, 4), reason=reason)
            for score, r, reason in scored[:limit]
        ]
        return {
            "strategy": strategy,
            "profile_summary": profile_summary,
            "books": books,
        }

    def get_rankings(
        self,
        rank_type: str = "weighted",
        category: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        conn = get_connection(self.db_path)
        try:
            where_clauses: list[str] = []
            params: list[Any] = []
            if category:
                where_clauses.append("category = ?")
                params.append(category.strip())

            if rank_type == "rating":
                rating_where = where_clauses + ["rating_count >= 15"]
                sql = (
                    f"SELECT * FROM books WHERE {' AND '.join(rating_where)} "
                    "ORDER BY rating DESC, rating_count DESC LIMIT ?"
                )
                rows = conn.execute(sql, params + [limit]).fetchall()
                if not rows:
                    fallback_where = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
                    rows = conn.execute(
                        f"SELECT * FROM books {fallback_where} ORDER BY rating DESC, rating_count DESC LIMIT ?",
                        params + [limit],
                    ).fetchall()
            elif rank_type == "popular":
                where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
                rows = conn.execute(
                    f"SELECT * FROM books {where_sql} ORDER BY rating_count DESC, rating DESC LIMIT ?",
                    params + [limit],
                ).fetchall()
            else:
                where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
                rows = conn.execute(
                    f"SELECT * FROM books {where_sql} ORDER BY weighted_score DESC, rating_count DESC LIMIT ?",
                    params + [limit],
                ).fetchall()
        finally:
            conn.close()

        return [
            row_to_book_card(r, match_score=round(float(r["weighted_score"] or 0.0) / 5.0, 4))
            for r in rows
        ]


def _extract_book_index(message: str) -> int | None:
    m = re.search(r"第\s*([1-9]|10|[一二两三四五六七八九十])\s*本", message)
    if not m:
        return None
    token = m.group(1)
    if token.isdigit():
        return int(token)
    return _CN_NUM_MAP.get(token)


def fallback_run_agent(
    user_id: int,
    user_message: str,
    use_profile: bool,
    user_profile: dict[str, Any] | None,
    chat_history: list[dict[str, Any]],
    last_recommended_books: list[dict[str, Any]] | None,
    search_engine: Any,
    db_callbacks: dict[str, Callable[..., Any]],
    max_steps: int = 5,
) -> dict[str, Any]:
    """当 agent.engine 尚未合入时使用的最小可用 Fallback Agent。"""
    msg = (user_message or "").strip()
    effective_use_profile = bool(use_profile and user_profile)

    # 1. 支持“把第 N 本加到书架”或按书名收藏
    if any(k in msg for k in _SHELF_ACTION_KEYWORDS):
        target_id: int | None = None
        target_title: str | None = None
        candidates = last_recommended_books or []
        idx = _extract_book_index(msg)
        if idx is not None and candidates:
            for item in candidates:
                if int(item.get("index") or 0) == idx:
                    target_id = int(item["id"])
                    target_title = str(item.get("title") or "")
                    break
        if target_id is None and candidates:
            for item in candidates:
                title = str(item.get("title") or "")
                if title and title in msg:
                    target_id = int(item["id"])
                    target_title = title
                    break

        if target_id is not None:
            detail_fn = db_callbacks.get("get_book_detail")
            add_fn = db_callbacks.get("add_to_shelf")
            detail = detail_fn(target_id) if callable(detail_fn) else None
            if detail is None:
                return {
                    "reply": f"抱歉，书库中未找到编号为 {target_id} 的图书。",
                    "ask_user": None,
                    "recommended_books": [],
                    "shelf_updated": [],
                    "tool_trace": [
                        {
                            "tool": "get_book_detail",
                            "args": {"book_id": target_id},
                            "summary": "未找到对应图书",
                        }
                    ],
                    "used_profile": effective_use_profile,
                }
            res = add_fn(user_id=user_id, book_id=target_id, source="agent")
            title_display = res.get("title") or target_title or detail.get("title") or ""
            action = res.get("action", "added")
            reply = (
                f"已为你把《{title_display}》加入书架！"
                if action == "added"
                else f"《{title_display}》已经在你的书架里啦。"
            )
            return {
                "reply": reply,
                "ask_user": None,
                "recommended_books": [],
                "shelf_updated": [
                    {"book_id": target_id, "title": title_display, "action": action}
                ],
                "tool_trace": [
                    {
                        "tool": "add_to_shelf",
                        "args": {"book_id": target_id},
                        "summary": f"已将《{title_display}》加入用户书架 ({action})",
                    }
                ],
                "used_profile": effective_use_profile,
            }

    # 2. 模糊需求触发 ask_user 选项卡片
    if len(msg) <= 16 and any(p in msg for p in _VAGUE_PATTERNS):
        options = ["烧脑推理小说", "实用编程入门", "深度中国文学", "轻松绘本随笔"]
        question = "你现在更想读哪个方向？"
        return {
            "reply": "当前为后端 Fallback 导读模式（Agent 模块尚未合入），先帮我缩小一下方向吧：",
            "ask_user": {"question": question, "options": options},
            "recommended_books": [],
            "shelf_updated": [],
            "tool_trace": [
                {
                    "tool": "ask_user",
                    "args": {"question": question, "options": options},
                    "summary": "发起偏好追问卡片",
                }
            ],
            "used_profile": effective_use_profile,
        }

    # 3. 检索推荐
    matched_cat = next((c for c in BOOK_CATEGORIES if c in msg), None)
    results = search_engine.search_books(
        query=msg if not matched_cat else "",
        category=matched_cat,
        top_k=5,
        mode="keyword",
    )
    if not results and matched_cat:
        results = search_engine.search_books(query="", category=matched_cat, top_k=5, mode="keyword")
    if not results:
        results = search_engine.search_books(query="", top_k=3, mode="keyword")

    recommended: list[dict[str, Any]] = []
    for idx, book in enumerate(results[:5], start=1):
        item = dict(book)
        item["index"] = idx
        item["reason"] = item.get("reason") or "后端降级检索匹配"
        recommended.append(item)

    if recommended:
        names = "、".join(f"{b['index']}.《{b['title']}》" for b in recommended)
        reply = f"（Fallback 降级模式）为你找到以下图书：{names}"
    else:
        reply = "（Fallback 降级模式）当前书库尚未导入图书数据，请先由 Role A 运行 build_sqlite.py。"

    return {
        "reply": reply,
        "ask_user": None,
        "recommended_books": recommended,
        "shelf_updated": [],
        "tool_trace": [
            {
                "tool": "search_books",
                "args": {"query": msg, "category": matched_cat, "top_k": 5},
                "summary": f"降级检索命中 {len(recommended)} 本候选书",
            }
        ],
        "used_profile": effective_use_profile,
    }


def create_search_engine(
    db_path: str,
    vectors_path: str,
    book_id_map_path: str,
) -> Any:
    """优先加载 Role A 的 BookSearchEngine，未合入时自动降级为 FallbackBookSearchEngine。"""
    try:
        from data_pipeline.recommender import BookSearchEngine

        engine = BookSearchEngine(
            db_path=db_path,
            vectors_path=vectors_path,
            book_id_map_path=book_id_map_path,
        )
        logger.info("已加载真实 BookSearchEngine（data_pipeline.recommender）")
        return engine
    except ImportError as exc:
        logger.warning("未检测到 data_pipeline.recommender (%s)，使用 FallbackBookSearchEngine", exc)
        return FallbackBookSearchEngine(
            db_path=db_path,
            vectors_path=vectors_path,
            book_id_map_path=book_id_map_path,
        )


def resolve_run_agent() -> Callable[..., dict[str, Any]]:
    """优先加载 Role B 的 run_agent，未合入时自动降级为 fallback_run_agent。"""
    try:
        from agent.engine import run_agent

        return run_agent
    except ImportError as exc:
        logger.warning("未检测到 agent.engine (%s)，使用 fallback_run_agent", exc)
        return fallback_run_agent
