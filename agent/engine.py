"""DeepSeek 原生 Tool Calling 主循环。"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Mapping
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - 依赖缺失时由 run_agent 兜底
    load_dotenv = None  # type: ignore[assignment]

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover - 依赖缺失时由 run_agent 兜底
    OpenAI = None  # type: ignore[assignment,misc]

from .prompts import build_system_prompt
from .tools import TOOLS, execute_tool


logger = logging.getLogger(__name__)

DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEFAULT_DEEPSEEK_MODEL = "deepseek-flash"
DEFAULT_REASONING_EFFORT = "low"
_REASONING_EFFORTS = {"none", "low", "high", "max"}
FALLBACK_REPLY = (
    "AI 导读服务暂时繁忙，请稍后再试，或先使用顶部搜索框查找图书。"
)
_MAX_RECOMMENDED_BOOKS = 5
_MAX_HISTORY_MESSAGES = 12
_MAX_HISTORY_CONTENT_CHARS = 6000
_TITLE_PUNCTUATION_RE = re.compile(r"[\s《》〈〉“”\"'‘’「」『』【】\[\]()（）]+")
_TOOL_MARKUP_RE = re.compile(
    r"<[｜|]{2}\s*DSML\s*[｜|]{2}|</?[｜|]{2}|<\|?tool[_▁\s]?calls?|"
    r"<\s*(?:tool_call|function_call)\b",
    re.IGNORECASE,
)
_FINALIZATION_INSTRUCTION = (
    "工具调用轮次已达到上限。请只依据上面已经返回的工具结果，"
    "立即用简短自然的中文给出最终回复。不要再调用任何工具，"
    "也不要在回复中输出 DSML、XML、JSON 工具调用标记、工具名称或参数。"
)


def _field(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, Mapping):
        return value.get(name, default)
    try:
        return getattr(value, name)
    except (AttributeError, TypeError):
        return default


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and not value.is_integer():
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_text(value: Any, *, limit: int | None = None) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if limit is not None and len(text) > limit:
        text = text[:limit]
    return text


def _create_client() -> Any:
    """按环境变量创建原生 OpenAI 客户端，不在代码中保存任何密钥。"""
    global load_dotenv, OpenAI
    if load_dotenv is None:
        from dotenv import load_dotenv as _load_dotenv

        load_dotenv = _load_dotenv
    load_dotenv()
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key or api_key == "your_deepseek_api_key_here":
        raise RuntimeError("未配置 DEEPSEEK_API_KEY")

    if OpenAI is None:
        from openai import OpenAI as _OpenAI

        OpenAI = _OpenAI

    base_url = (
        os.getenv("DEEPSEEK_BASE_URL", "").strip()
        or DEFAULT_DEEPSEEK_BASE_URL
    )
    return OpenAI(api_key=api_key, base_url=base_url, timeout=25.0, max_retries=1)


def _model_name() -> str:
    return (
        os.getenv("DEEPSEEK_MODEL", "").strip()
        or DEFAULT_DEEPSEEK_MODEL
    )

def _reasoning_effort() -> str:
    value = os.getenv(
        "DEEPSEEK_REASONING_EFFORT",
        DEFAULT_REASONING_EFFORT,
    ).strip().lower()
    if value not in _REASONING_EFFORTS:
        return DEFAULT_REASONING_EFFORT
    return value


def _empty_result(used_profile: bool) -> dict[str, Any]:
    return {
        "reply": FALLBACK_REPLY,
        "ask_user": None,
        "recommended_books": [],
        "shelf_updated": [],
        "tool_trace": [],
        "used_profile": used_profile,
    }


def _normalise_history(chat_history: list[dict] | None) -> list[dict[str, str]]:
    if not isinstance(chat_history, list):
        return []

    messages: list[dict[str, str]] = []
    for item in chat_history:
        role = _field(item, "role")
        content = _field(item, "content")
        if role not in {"user", "assistant"} or not isinstance(content, str):
            continue
        text = content.strip()
        if not text:
            continue
        if len(text) > _MAX_HISTORY_CONTENT_CHARS:
            text = text[-_MAX_HISTORY_CONTENT_CHARS:]
        messages.append({"role": role, "content": text})
    return messages[-_MAX_HISTORY_MESSAGES:]


def _looks_like_tool_markup(text: str) -> bool:
    if _TOOL_MARKUP_RE.search(text):
        return True
    folded = text.casefold()
    return "dsml" in folded and (
        "invoke" in folded or "tool" in folded or "calls" in folded
    )


def _normalise_tool_call(
    tool_call: Any,
    fallback_id: str,
) -> dict[str, Any]:
    call_id = _as_text(_field(tool_call, "id")) or fallback_id
    function = _field(tool_call, "function")
    name = _as_text(_field(function, "name"))
    arguments = _field(function, "arguments", "{}")
    if arguments is None:
        arguments = "{}"
    elif not isinstance(arguments, str):
        try:
            arguments = json.dumps(arguments, ensure_ascii=False)
        except (TypeError, ValueError):
            arguments = "{}"

    return {
        "id": call_id,
        "type": _as_text(_field(tool_call, "type")) or "function",
        "function": {"name": name, "arguments": arguments},
    }


def _assistant_message(
    content: Any,
    tool_calls: list[dict[str, Any]],
    message: Any,
) -> dict[str, Any]:
    assistant: dict[str, Any] = {
        "role": "assistant",
        "content": content or "",
        "tool_calls": tool_calls,
    }
    reasoning = _field(message, "reasoning_content")
    if reasoning is None:
        extra = _field(message, "model_extra")
        if isinstance(extra, Mapping):
            reasoning = extra.get("reasoning_content")
    if reasoning is not None:
        assistant["reasoning_content"] = reasoning
    return assistant


def _call_model(
    client: Any,
    *,
    model: str,
    messages: list[dict[str, Any]],
    use_tools: bool,
) -> Any:
    kwargs: dict[str, Any] = {"model": model, "messages": messages}
    kwargs["reasoning_effort"] = _reasoning_effort()

    if use_tools:
        kwargs["tools"] = TOOLS
        kwargs["tool_choice"] = "auto"

    return client.chat.completions.create(**kwargs)


def _first_message(response: Any) -> Any:
    choices = _field(response, "choices")
    if not isinstance(choices, (list, tuple)) or not choices:
        raise ValueError("模型响应缺少 choices")
    message = _field(choices[0], "message")
    if message is None:
        raise ValueError("模型响应缺少 message")
    return message


def _tool_call_blocks(message: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    raw_calls = _field(message, "tool_calls")
    if not isinstance(raw_calls, (list, tuple)) or not raw_calls:
        return [], []

    normalised: list[dict[str, Any]] = []
    blocks: list[dict[str, Any]] = []
    for index, raw_call in enumerate(raw_calls):
        call = _normalise_tool_call(raw_call, fallback_id=f"call_{index}")
        normalised.append(call)
        blocks.append(
            {
                "id": call["id"],
                "name": call["function"]["name"],
                "arguments": call["function"]["arguments"],
            }
        )
    return normalised, blocks


def _add_candidates(
    candidates: list[dict[str, Any]],
    index_by_id: dict[int, int],
    books: Any,
) -> None:
    if not isinstance(books, (list, tuple)):
        return
    for book in books:
        if not isinstance(book, Mapping):
            continue
        book_id = _as_int(book.get("id"))
        if book_id is None or book_id <= 0:
            continue
        incoming = dict(book)
        if book_id in index_by_id:
            existing = candidates[index_by_id[book_id]]
            for key, value in incoming.items():
                if value is not None and value != "":
                    existing[key] = value
        else:
            index_by_id[book_id] = len(candidates)
            candidates.append(incoming)


def _normalise_title_for_match(value: str) -> str:
    return _TITLE_PUNCTUATION_RE.sub("", value).casefold()


def _normalise_book_card(
    book: Mapping[str, Any],
) -> dict[str, Any] | None:
    book_id = _as_int(book.get("id"))
    title = _as_text(book.get("title"))
    if book_id is None or book_id <= 0 or not title:
        return None

    publish_year = _as_int(book.get("publish_year"))
    card: dict[str, Any] = {
        "id": book_id,
        "title": title,
        "author": _as_text(book.get("author")) or "未知作者",
        "publisher": _as_text(book.get("publisher")),
        "publish_year": publish_year,
        "isbn": _as_text(book.get("isbn")),
        "rating": _as_float(book.get("rating")),
        "rating_count": max(0, _as_int(book.get("rating_count")) or 0),
        "weighted_score": _as_float(book.get("weighted_score")),
        "category": _as_text(book.get("category")),
        "summary": _as_text(book.get("summary")),
        "cover_url": book.get("cover_url") if isinstance(book.get("cover_url"), str) else None,
        "source_url": _as_text(book.get("source_url")),
    }

    if isinstance(book.get("in_shelf"), bool):
        card["in_shelf"] = book["in_shelf"]
    match_score = book.get("match_score")
    if match_score is not None and not isinstance(match_score, bool):
        try:
            card["match_score"] = float(match_score)
        except (TypeError, ValueError):
            pass
    reason = _as_text(book.get("reason"))
    if reason:
        card["reason"] = reason
    return card


def _build_recommended_books(
    reply: str,
    candidates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    seen: set[int] = set()
    for candidate in candidates:
        card = _normalise_book_card(candidate)
        if card is None or card["id"] in seen:
            continue
        seen.add(card["id"])
        cards.append(card)

    if not cards:
        return []

    normalised_reply = _normalise_title_for_match(reply)
    mentioned: list[tuple[int, int, dict[str, Any]]] = []
    rest: list[tuple[int, int, dict[str, Any]]] = []
    for order, card in enumerate(cards):
        title = _normalise_title_for_match(card["title"])
        position = normalised_reply.find(title) if title else -1
        if position >= 0:
            mentioned.append((position, order, card))
        else:
            rest.append((order, order, card))

    mentioned.sort(key=lambda entry: (entry[0], entry[1]))
    rest.sort(
        key=lambda entry: (
            -_as_float(entry[2].get("match_score"), default=-1.0),
            entry[1],
        )
    )

    selected = mentioned + rest
    result: list[dict[str, Any]] = []
    for index, (_, _, card) in enumerate(selected[:_MAX_RECOMMENDED_BOOKS], start=1):
        result.append({"index": index, **card})
    return result


def _local_reply(candidates: list[dict[str, Any]]) -> str:
    if candidates:
        return (
            "已为你整理出以下候选图书，请查看下方卡片；"
            "如果想进一步筛选，可以告诉我更具体的题材或阅读偏好。"
        )
    return "想找什么类型的书？可以告诉我题材、作者或阅读场景，我来帮你检索。"


def _usable_reply(text: str, candidates: list[dict[str, Any]]) -> str:
    reply = _as_text(text)
    if not reply or _looks_like_tool_markup(reply):
        return _local_reply(candidates)
    return reply


def _safe_execute_tool(
    name: str,
    arguments: str,
    *,
    user_id: int,
    search_engine: object,
    db_callbacks: dict,
) -> tuple[str, dict[str, Any]]:
    try:
        content, details = execute_tool(
            name,
            arguments,
            user_id,
            search_engine,
            db_callbacks,
        )
        if isinstance(details, Mapping):
            return content, dict(details)
        return content, {}
    except Exception:
        return (
            json.dumps(
                {"error": "工具执行出现异常，请稍后再试。"},
                ensure_ascii=False,
            ),
            {
                "trace_item": {
                    "tool": name,
                    "args": {},
                    "summary": "工具执行异常",
                }
            },
        )


def run_agent(
    user_id: int,
    user_message: str,
    use_profile: bool,
    user_profile: dict | None,
    chat_history: list[dict],
    last_recommended_books: list[dict] | None,
    search_engine: object,
    db_callbacks: dict,
    max_steps: int = 5,
) -> dict:
    """运行一轮 AI 导读 Agent，返回与 ``POST /api/chat`` 对齐的字段。"""
    profile_available = bool(use_profile and user_profile)
    try:
        step_limit = max(1, int(max_steps))
    except (TypeError, ValueError):
        step_limit = 5

    try:
        system_prompt = build_system_prompt(
            use_profile,
            user_profile,
            last_recommended_books,
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            *_normalise_history(chat_history),
            {"role": "user", "content": _as_text(user_message)},
        ]

        client = _create_client()
        model = _model_name()
        candidates: list[dict[str, Any]] = []
        candidate_index: dict[int, int] = {}
        shelf_updated: list[dict[str, Any]] = []
        tool_trace: list[dict[str, Any]] = []

        for _ in range(step_limit):
            response = _call_model(
                client,
                model=model,
                messages=messages,
                use_tools=True,
            )
            message = _first_message(response)
            content = _field(message, "content")
            content_text = _as_text(content)
            tool_calls, tool_blocks = _tool_call_blocks(message)

            if not tool_calls:
                reply = _usable_reply(content_text, candidates)
                return {
                    "reply": reply,
                    "ask_user": None,
                    "recommended_books": _build_recommended_books(reply, candidates),
                    "shelf_updated": shelf_updated,
                    "tool_trace": tool_trace,
                    "used_profile": profile_available,
                }

            # ask_user 具有最高优先级：只要出现就立即短路，不执行同轮其他工具。
            ask_block = next(
                (block for block in tool_blocks if block["name"] == "ask_user"),
                None,
            )
            if ask_block is not None:
                _, ask_details = _safe_execute_tool(
                    "ask_user",
                    ask_block["arguments"],
                    user_id=user_id,
                    search_engine=search_engine,
                    db_callbacks=db_callbacks,
                )
                trace_item = ask_details.get("trace_item")
                if isinstance(trace_item, Mapping):
                    tool_trace.append(dict(trace_item))
                ask_payload = ask_details.get("ask_user_payload")
                if not isinstance(ask_payload, Mapping):
                    ask_payload = {
                        "question": "你更想读哪一类书？",
                        "options": ["编程", "推理", "中国文学", "投资"],
                    }
                payload = {
                    "question": _as_text(ask_payload.get("question"))
                    or "你更想读哪一类书？",
                    "options": list(ask_payload.get("options") or []),
                }
                safe_content = (
                    ""
                    if _looks_like_tool_markup(content_text)
                    else content_text
                )
                reply = safe_content or payload["question"]
                return {
                    "reply": reply,
                    "ask_user": payload,
                    "recommended_books": [],
                    "shelf_updated": [],
                    "tool_trace": tool_trace,
                    "used_profile": profile_available,
                }

            messages.append(_assistant_message(content_text, tool_calls, message))

            for block in tool_blocks:
                tool_content, details = _safe_execute_tool(
                    block["name"],
                    block["arguments"],
                    user_id=user_id,
                    search_engine=search_engine,
                    db_callbacks=db_callbacks,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": block["id"],
                        "content": tool_content,
                    }
                )
                trace_item = details.get("trace_item")
                if isinstance(trace_item, Mapping):
                    tool_trace.append(dict(trace_item))
                _add_candidates(
                    candidates,
                    candidate_index,
                    details.get("books_found"),
                )
                shelf_event = details.get("shelf_event")
                if isinstance(shelf_event, Mapping):
                    shelf_updated.append(dict(shelf_event))
                ask_payload = details.get("ask_user_payload")
                if isinstance(ask_payload, Mapping) and block["name"] == "ask_user":
                    # 正常情况下 ask_user 已在上方短路；这里仅作防御性收尾。
                    return {
                        "reply": content_text or _as_text(ask_payload.get("question")),
                        "ask_user": dict(ask_payload),
                        "recommended_books": [],
                        "shelf_updated": [],
                        "tool_trace": tool_trace,
                        "used_profile": profile_available,
                    }

        # 达到工具轮次上限后，额外发一次不带 tools 的收尾请求。
        # 明确要求只输出自然语言，避免模型把工具调用标记直接写进 content。
        messages.append({"role": "system", "content": _FINALIZATION_INSTRUCTION})
        final_response = _call_model(
            client,
            model=model,
            messages=messages,
            use_tools=False,
        )
        final_message = _first_message(final_response)
        reply = _usable_reply(
            _as_text(_field(final_message, "content")),
            candidates,
        )
        return {
            "reply": reply,
            "ask_user": None,
            "recommended_books": _build_recommended_books(reply, candidates),
            "shelf_updated": shelf_updated,
            "tool_trace": tool_trace,
            "used_profile": profile_available,
        }
    except Exception:
        logger.exception("run_agent failed (user_id=%s, use_profile=%s)", user_id, use_profile)
        return _empty_result(profile_available)
