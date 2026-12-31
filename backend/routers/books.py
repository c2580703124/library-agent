"""图书相关 6 个路由（严格保持静态路径在 /{book_id} 之前注册）。"""

from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request

from backend import db
from backend.routers.users import require_reader

router = APIRouter(prefix="/api/books", tags=["books"])


def _normalize_book_card(book: dict[str, Any], shelf_set: set[int] | None) -> dict[str, Any]:
    item = dict(book)
    raw_cover_url = item.get("cover_url")
    raw_cover_path = item.get("cover_path")
    if isinstance(raw_cover_url, str) and raw_cover_url.startswith("/covers/"):
        item["cover_url"] = raw_cover_url
    elif raw_cover_path:
        item["cover_url"] = db.format_cover_url(raw_cover_path)
    elif raw_cover_url:
        item["cover_url"] = db.format_cover_url(raw_cover_url)
    else:
        item["cover_url"] = None

    item.pop("cover_path", None)
    if shelf_set is not None and item.get("id") is not None:
        item["in_shelf"] = int(item["id"]) in shelf_set
    elif item.get("in_shelf") is None:
        item["in_shelf"] = False
    return item


def _parse_exclude_ids(raw: str | None) -> set[int]:
    if not raw or not raw.strip():
        return set()
    result: set[int] = set()
    for part in raw.split(","):
        token = part.strip()
        if not token:
            continue
        try:
            result.add(int(token))
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"exclude_ids 参数格式非法（应为逗号分隔的整数）: {token}",
            ) from exc
    return result


# 1. GET /api/books/categories
@router.get("/categories")
def get_categories_endpoint(request: Request) -> dict:
    db_path = getattr(request.app.state, "db_path", None)
    return {"categories": db.get_categories(db_path=db_path)}


# 2. GET /api/books/recommendations
@router.get("/recommendations")
def get_recommendations_endpoint(
    request: Request,
    user_id: int = Query(..., description="用户 ID"),
    limit: int = Query(12, ge=1, le=30, description="推荐数量"),
    exclude_ids: str | None = Query(None, description="逗号分隔的 work_id，用于换一批"),
) -> dict:
    require_reader(request, user_id)
    db_path = request.app.state.db_path
    user = db.get_user(user_id, db_path=db_path)
    if user is None:
        raise HTTPException(status_code=404, detail=f"用户不存在: user_id={user_id}")

    excluded = _parse_exclude_ids(exclude_ids)
    shelf_book_ids = db.get_user_shelf_book_ids(user_id, db_path=db_path)
    recent_queries = db.get_recent_queries(user_id, limit=5, db_path=db_path)
    shelf_set = set(shelf_book_ids)

    engine = request.app.state.search_engine
    rec_result = engine.recommend_for_user(
        user_id=user_id,
        dataset_user_id=user.get("dataset_user_id"),
        shelf_book_ids=shelf_book_ids,
        recent_queries=recent_queries,
        limit=limit,
        exclude_ids=excluded,
    )
    books = [
        _normalize_book_card(b, shelf_set=shelf_set)
        for b in rec_result.get("books", [])
    ]
    return {
        "user_id": user_id,
        "strategy": rec_result.get("strategy", "cold_start_popular"),
        "profile_summary": rec_result.get(
            "profile_summary",
            {
                "shelf_count": len(shelf_book_ids),
                "top_categories": [],
                "recent_queries": recent_queries,
                "has_als_profile": False,
            },
        ),
        "books": books,
    }


# 3. GET /api/books/rankings
@router.get("/rankings")
def get_rankings_endpoint(
    request: Request,
    type: Literal["weighted", "rating", "popular"] = Query("weighted", description="榜单类型"),
    category: str | None = Query(None, description="可选，26 个主类目之一"),
    limit: int = Query(20, ge=1, le=100, description="返回数量"),
    user_id: int | None = Query(None, description="可选，用于标记 in_shelf"),
) -> dict:
    require_reader(request, user_id)
    db_path = request.app.state.db_path
    clean_category = category.strip() if category and category.strip() else None
    shelf_set = db.get_user_shelf_book_id_set(user_id, db_path=db_path) if user_id is not None else None

    engine = request.app.state.search_engine
    raw_books = engine.get_rankings(
        rank_type=type,
        category=clean_category,
        limit=limit,
    )
    books = [_normalize_book_card(b, shelf_set=shelf_set) for b in raw_books]
    return {
        "type": type,
        "category": clean_category,
        "books": books,
    }


# 4. GET /api/books/analytics
@router.get("/analytics")
def get_analytics_endpoint() -> dict:
    analytics_path = db.get_spark_analytics_path()
    if not analytics_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"未找到 PySpark 统计与 ALS 评估文件（{analytics_path.name}），请先由 Role A 运行 data_pipeline/spark_als_pipeline.py",
        )
    try:
        data = json.loads(analytics_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"读取 spark_analytics.json 失败: {exc}") from exc
    return data


# 5. GET /api/books/search
@router.get("/search")
def search_books_endpoint(
    request: Request,
    q: str = Query("", description="关键词或自然语言查询"),
    category: str | None = Query(None, description="可选，26 个主类目之一"),
    min_rating: float | None = Query(None, ge=0.0, le=5.0, description="最低星级（5 星制，0.0 ~ 5.0）"),
    mode: Literal["hybrid", "keyword"] = Query("hybrid", description="检索模式"),
    user_id: int | None = Query(None, description="可选，同时有非空 q 时写入搜索历史"),
    limit: int = Query(20, ge=1, le=50, description="返回数量"),
) -> dict:
    require_reader(request, user_id)
    db_path = request.app.state.db_path
    clean_q = q.strip()
    clean_category = category.strip() if category and category.strip() else None

    if clean_q and user_id is not None:
        db.add_search_history(user_id=user_id, query=clean_q, db_path=db_path)

    shelf_set = db.get_user_shelf_book_id_set(user_id, db_path=db_path) if user_id is not None else None
    engine = request.app.state.search_engine
    vectors_loaded = bool(getattr(engine, "vectors_loaded", False))
    fallback_mode = "hybrid" if (mode == "hybrid" and vectors_loaded and clean_q) else "keyword"

    raw_books = engine.search_books(
        query=clean_q,
        category=clean_category,
        min_rating=min_rating,
        top_k=limit,
        mode=mode,
    )
    reported_mode = getattr(engine, "mode_used", None)
    mode_used = reported_mode if reported_mode in ("hybrid", "keyword") else fallback_mode
    books = [_normalize_book_card(b, shelf_set=shelf_set) for b in raw_books]
    return {
        "query": clean_q,
        "mode_used": mode_used,
        "total": len(books),
        "books": books,
    }


# 6. GET /api/books/{book_id} —— 必须放在所有静态路径之后！
@router.get("/{book_id}")
def get_book_detail_endpoint(
    book_id: int,
    request: Request,
    user_id: int | None = Query(None, description="可选，用于标记 in_shelf"),
) -> dict:
    require_reader(request, user_id)
    db_path = request.app.state.db_path
    detail = db.get_book_detail(book_id=book_id, user_id=user_id, db_path=db_path)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"未找到图书: book_id={book_id}")
    return detail
