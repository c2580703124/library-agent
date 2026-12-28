"""四个 Tool Calling Schema 与统一分发器。"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

from shared.constants import BOOK_CATEGORIES


MAX_REVIEWS = 5
MAX_REVIEW_CHARS = 240

_CATEGORY_TEXT = " / ".join(BOOK_CATEGORIES)
_BOOK_CARD_FIELDS = (
    "id",
    "title",
    "author",
    "publisher",
    "publish_year",
    "isbn",
    "rating",
    "rating_count",
    "weighted_score",
    "category",
    "summary",
    "cover_url",
    "source_url",
    "in_shelf",
    "match_score",
    "reason",
)
_BOOK_DETAIL_FIELDS = (
    *_BOOK_CARD_FIELDS,
    "edition_title",
    "version_count",
    "description_type",
    "provider",
)
_DEFAULT_ASK_OPTIONS = ("编程", "推理", "中国文学", "投资")


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_books",
            "description": (
                "在图书馆书库（2,025 本纯图书）中检索图书。支持自然语言语义检索、"
                "26 类目过滤、作者和最低星级过滤（5 星制）。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "搜索关键词或自然语言需求描述，如 '适合零基础的 Python 入门书' "
                            "或 '反转震撼的推理小说'"
                        ),
                    },
                    "category": {
                        "type": "string",
                        "description": f"可选，限定 26 个类目之一（{_CATEGORY_TEXT}）",
                    },
                    "author": {
                        "type": "string",
                        "description": "可选，作者名关键词",
                    },
                    "min_rating": {
                        "type": "number",
                        "description": "可选，最低星级（5 星制，范围 0.0 ~ 5.0，如 4.0）",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "可选，返回数量，默认 5，最大 10",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_book_detail",
            "description": (
                "根据 book_id (work_id) 查询某本书的完整简介、出版信息及高赞真实读者短评，"
                "用于推荐前核验口碑和回答细节追问。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "book_id": {
                        "type": "integer",
                        "description": "书库中的图书 ID (work_id)",
                    }
                },
                "required": ["book_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ask_user",
            "description": (
                "当用户需求模糊（如仅说'想看点有意思的'或'随便推荐几本'）且缺少题材/风格偏好时调用，"
                "向用户展示 2~4 个可点击选项卡片进行追问。调用后本轮立即结束。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "简短友好的追问问题",
                    },
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 2,
                        "maxItems": 4,
                        "description": "2 到 4 个简短可点击选项（每个不超过 12 个字）",
                    },
                },
                "required": ["question", "options"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_shelf",
            "description": (
                "将指定图书加入当前用户的收藏书架。当用户明确表达'把第N本加到书架'或'收藏《xxx》'时调用。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "book_id": {
                        "type": "integer",
                        "description": (
                            "目标图书的真实 book_id (work_id)，必须来自上下文候选/推荐列表，严禁猜测"
                        ),
                    }
                },
                "required": ["book_id"],
            },
        },
    },
]


def _dump_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _parse_arguments(arguments: Any) -> tuple[dict[str, Any] | None, str | None]:
    if isinstance(arguments, Mapping):
        return dict(arguments), None
    if isinstance(arguments, str):
        try:
            parsed = json.loads(arguments or "{}")
        except (TypeError, ValueError):
            return None, "工具参数不是合法 JSON"
        if not isinstance(parsed, dict):
            return None, "工具参数必须是 JSON 对象"
        return parsed, None
    return None, "工具参数格式无效"


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and not value.is_integer():
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_text(value: Any, *, limit: int = 200) -> str:
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if len(text) > limit:
        text = text[:limit].rstrip() + "…"
    return text


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _json_safe_args(value: Any) -> dict[str, Any]:
    """Trace 中避免混入不可序列化或过长对象。"""
    if not isinstance(value, Mapping):
        return {}
    result: dict[str, Any] = {}
    for key, item in value.items():
        if isinstance(item, str):
            result[str(key)] = _as_text(item, limit=300)
        elif isinstance(item, (int, float, bool)) or item is None:
            result[str(key)] = item
        elif isinstance(item, (list, tuple)):
            result[str(key)] = [
                _as_text(element, limit=80)
                if isinstance(element, str)
                else element
                for element in item
                if isinstance(element, (str, int, float, bool)) or element is None
            ]
        else:
            result[str(key)] = _as_text(item, limit=200)
    return result


def _result(
    content: Any,
    *,
    tool: str,
    args: dict[str, Any],
    summary: str,
    books_found: list[dict[str, Any]] | None = None,
    shelf_event: dict[str, Any] | None = None,
    ask_user_payload: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    return _dump_json(content), {
        "trace_item": {"tool": tool, "args": args, "summary": summary},
        "books_found": books_found or [],
        "shelf_event": shelf_event,
        "ask_user_payload": ask_user_payload,
    }


def _card_payload(book: Mapping[str, Any]) -> dict[str, Any]:
    return {key: book[key] for key in _BOOK_CARD_FIELDS if key in book}


def _prepare_reviews(reviews: Any) -> list[dict[str, Any]]:
    if not isinstance(reviews, (list, tuple)):
        return []

    candidates = [item for item in reviews if isinstance(item, Mapping)]
    candidates.sort(
        key=lambda item: _as_int(item.get("vote_count")) or 0,
        reverse=True,
    )

    prepared: list[dict[str, Any]] = []
    for item in candidates[:MAX_REVIEWS]:
        review: dict[str, Any] = {
            "star": _as_int(item.get("star")) or 0,
            "vote_count": _as_int(item.get("vote_count")) or 0,
            "review_date": _as_text(item.get("review_date") or item.get("date"), limit=32),
            "comment": _as_text(item.get("comment"), limit=MAX_REVIEW_CHARS),
        }
        review_id = _as_int(item.get("id"))
        if review_id is not None:
            review["id"] = review_id
        prepared.append(review)
    return prepared


def _detail_payload(book: Mapping[str, Any]) -> dict[str, Any]:
    payload = {key: book[key] for key in _BOOK_DETAIL_FIELDS if key in book}
    payload["reviews"] = _prepare_reviews(book.get("reviews"))
    return payload


def _search_books(
    args: dict[str, Any],
    search_engine: object,
) -> tuple[str, dict[str, Any]]:
    query_value = args.get("query", "")
    query = _as_text(query_value, limit=500) if isinstance(query_value, str) else ""
    if not query and not isinstance(query_value, str):
        return _result(
            {"error": "query 必须是字符串。"},
            tool="search_books",
            args={},
            summary="检索参数无效",
        )

    category = args.get("category")
    if category is not None:
        if not isinstance(category, str):
            return _result(
                {"error": "category 必须是 26 个主类目之一的字符串。"},
                tool="search_books",
                args={"query": query},
                summary="检索参数无效",
            )
        category = category.strip() or None
        if category is not None and category not in BOOK_CATEGORIES:
            return _result(
                {"error": "category 不在允许的 26 个主类目中，请换一个类目。"},
                tool="search_books",
                args={"query": query, "category": category},
                summary="检索类目无效",
            )

    author_value = args.get("author")
    if author_value is not None and not isinstance(author_value, str):
        return _result(
            {"error": "author 必须是字符串。"},
            tool="search_books",
            args={"query": query},
            summary="检索参数无效",
        )
    author = _as_text(author_value, limit=100) or None

    min_rating: float | None = None
    if args.get("min_rating") is not None:
        min_rating = _as_float(args.get("min_rating"))
        if min_rating is None or not 0.0 <= min_rating <= 5.0:
            return _result(
                {"error": "min_rating 必须是 0.0 ~ 5.0 之间的数字。"},
                tool="search_books",
                args={"query": query},
                summary="检索最低星级无效",
            )

    top_k = _as_int(args.get("top_k")) if args.get("top_k") is not None else 5
    if top_k is None:
        top_k = 5
    top_k = max(1, min(top_k, 10))

    effective_args: dict[str, Any] = {"query": query, "top_k": top_k}
    if category is not None:
        effective_args["category"] = category
    if author is not None:
        effective_args["author"] = author
    if min_rating is not None:
        effective_args["min_rating"] = min_rating

    try:
        results = search_engine.search_books(
            query=query,
            category=category,
            author=author,
            min_rating=min_rating,
            top_k=top_k,
        )
        books = [dict(item) for item in (results or []) if isinstance(item, Mapping)]
    except Exception:
        return _result(
            {"error": "图书检索服务暂时不可用，请稍后再试。"},
            tool="search_books",
            args=effective_args,
            summary="图书检索失败",
        )

    payload_books = [_card_payload(book) for book in books]
    summary = (
        f"混合检索命中 {len(payload_books)} 本候选书"
        if payload_books
        else "混合检索未命中符合条件的图书"
    )
    return _result(
        {"query": query, "count": len(payload_books), "books": payload_books},
        tool="search_books",
        args=effective_args,
        summary=summary,
        books_found=books,
    )


def _get_book_detail(
    args: dict[str, Any],
    db_callbacks: Mapping[str, Any],
) -> tuple[str, dict[str, Any]]:
    raw_book_id = args.get("book_id")
    book_id = _as_int(raw_book_id)
    trace_args = {"book_id": raw_book_id} if raw_book_id is not None else {}
    if book_id is None or book_id <= 0:
        return _result(
            {"error": "book_id 必须是正整数。"},
            tool="get_book_detail",
            args=trace_args,
            summary="book_id 参数无效",
        )
    trace_args = {"book_id": book_id}

    callback = db_callbacks.get("get_book_detail")
    if not callable(callback):
        return _result(
            {"error": "图书详情服务暂时不可用，请稍后再试。"},
            tool="get_book_detail",
            args=trace_args,
            summary="图书详情回调未配置",
        )

    try:
        book = callback(book_id)
    except Exception:
        return _result(
            {"error": "图书详情服务暂时不可用，请稍后再试。"},
            tool="get_book_detail",
            args=trace_args,
            summary="图书详情查询失败",
        )

    if not isinstance(book, Mapping):
        return _result(
            {"error": "书库中未找到该 book_id，请确认上一轮推荐编号。"},
            tool="get_book_detail",
            args=trace_args,
            summary=f"查询 book_id={book_id} 未找到图书",
        )

    detail = dict(book)
    payload = _detail_payload(detail)
    title = _as_text(detail.get("title"), limit=100) or f"book_id={book_id}"
    review_count = len(payload["reviews"])
    summary = (
        f"读取《{title}》详情并核验 {review_count} 条高赞读者短评"
        if review_count
        else f"读取《{title}》详情并核验简介"
    )
    return _result(
        payload,
        tool="get_book_detail",
        args=trace_args,
        summary=summary,
        books_found=[detail],
    )


def _normalise_ask_user(args: dict[str, Any]) -> dict[str, Any]:
    question = _as_text(args.get("question"), limit=160) or "你更想读哪一类书？"

    raw_options = args.get("options")
    source = raw_options if isinstance(raw_options, (list, tuple)) else []
    options: list[str] = []
    for item in source:
        if not isinstance(item, str):
            continue
        text = " ".join(item.split())[:12].rstrip()
        if text and text not in options:
            options.append(text)
        if len(options) == 4:
            break

    for fallback in _DEFAULT_ASK_OPTIONS:
        if len(options) >= 2:
            break
        if fallback not in options:
            options.append(fallback)

    return {"question": question, "options": options[:4]}


def _ask_user(args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    payload = _normalise_ask_user(args)
    summary = f"发起 {len(payload['options'])} 选 1 偏好追问卡片"
    return _result(
        payload,
        tool="ask_user",
        args=payload,
        summary=summary,
        ask_user_payload=payload,
    )


def _add_to_shelf(
    args: dict[str, Any],
    user_id: int,
    db_callbacks: Mapping[str, Any],
) -> tuple[str, dict[str, Any]]:
    raw_book_id = args.get("book_id")
    book_id = _as_int(raw_book_id)
    trace_args = {"book_id": raw_book_id} if raw_book_id is not None else {}
    if book_id is None or book_id <= 0:
        return _result(
            {"error": "book_id 必须是正整数。"},
            tool="add_to_shelf",
            args=trace_args,
            summary="book_id 参数无效",
        )
    trace_args = {"book_id": book_id}

    get_detail = db_callbacks.get("get_book_detail")
    add_to_shelf = db_callbacks.get("add_to_shelf")
    if not callable(get_detail) or not callable(add_to_shelf):
        return _result(
            {"error": "书架服务暂时不可用，请稍后再试。"},
            tool="add_to_shelf",
            args=trace_args,
            summary="书架回调未配置",
        )

    try:
        book = get_detail(book_id)
    except Exception:
        return _result(
            {"error": "暂时无法核验该图书，请稍后再试。"},
            tool="add_to_shelf",
            args=trace_args,
            summary="加入书架前详情核验失败",
        )

    if not isinstance(book, Mapping):
        return _result(
            {
                "error": (
                    "书库中未找到该 book_id，未执行加书架。"
                    "请确认上一轮推荐编号，严禁猜测 book_id。"
                )
            },
            tool="add_to_shelf",
            args=trace_args,
            summary=f"book_id={book_id} 不存在，未加入书架",
        )

    try:
        event = add_to_shelf(user_id, book_id, source="agent")
    except Exception:
        return _result(
            {"error": "加入书架暂时失败，请稍后再试。"},
            tool="add_to_shelf",
            args=trace_args,
            summary=f"将 book_id={book_id} 加入书架失败",
        )

    if not isinstance(event, Mapping) or event.get("error"):
        return _result(
            {"error": "加入书架暂时失败，请稍后再试。"},
            tool="add_to_shelf",
            args=trace_args,
            summary=f"将 book_id={book_id} 加入书架失败",
        )

    action = event.get("action")
    if action not in {"added", "already_exists"}:
        return _result(
            {"error": "书架服务返回了无法识别的状态，请稍后再试。"},
            tool="add_to_shelf",
            args=trace_args,
            summary=f"将 book_id={book_id} 加入书架失败",
        )

    event_book_id = _as_int(event.get("book_id")) or book_id
    title = (
        _as_text(event.get("title"), limit=160)
        or _as_text(book.get("title"), limit=160)
        or f"book_id={book_id}"
    )
    shelf_event = {
        "book_id": event_book_id,
        "title": title,
        "action": action,
    }
    summary = (
        f"已将《{title}》加入用户书架 (added)"
        if action == "added"
        else f"《{title}》已在用户书架中 (already_exists)"
    )
    return _result(
        shelf_event,
        tool="add_to_shelf",
        args=trace_args,
        summary=summary,
        shelf_event=shelf_event,
    )


def execute_tool(
    name: str,
    args: Any,
    user_id: int,
    search_engine: object,
    db_callbacks: dict,
) -> tuple[str, dict]:
    """执行一个工具并返回 ``(给模型看的 JSON 字符串, 结构化副作用)``。

    分发器会吞掉参数错误、回调异常与检索异常，以 JSON 错误结果让模型自纠，
    不让异常穿透到 FastAPI。
    """
    tool_name = str(name or "")
    parsed_args, parse_error = _parse_arguments(args)
    callbacks = db_callbacks if isinstance(db_callbacks, Mapping) else {}

    if parse_error is not None or parsed_args is None:
        return _result(
            {"error": parse_error or "工具参数格式无效。"},
            tool=tool_name,
            args={},
            summary="工具参数解析失败",
        )

    try:
        if tool_name == "search_books":
            return _search_books(parsed_args, search_engine)
        if tool_name == "get_book_detail":
            return _get_book_detail(parsed_args, callbacks)
        if tool_name == "ask_user":
            return _ask_user(parsed_args)
        if tool_name == "add_to_shelf":
            return _add_to_shelf(parsed_args, user_id, callbacks)
    except Exception:
        return _result(
            {"error": "工具执行出现异常，请稍后再试。"},
            tool=tool_name,
            args=_json_safe_args(parsed_args),
            summary="工具执行异常",
        )

    return _result(
        {"error": f"未知工具：{tool_name}"},
        tool=tool_name,
        args=_json_safe_args(parsed_args),
        summary="未知工具，未能执行",
    )
