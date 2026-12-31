"""AI 导读对话路由：GET /api/chat/history、POST /api/chat。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from backend import db
from backend.routers.users import require_reader
from backend.fallbacks import resolve_run_agent
from shared.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _normalize_recommended_books(
    books: list[dict[str, Any]],
    shelf_set: set[int],
) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for idx, raw in enumerate(books, start=1):
        if not isinstance(raw, dict) or raw.get("id") is None:
            continue
        item = dict(raw)
        item["index"] = int(item.get("index") or idx)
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
        item["in_shelf"] = int(item["id"]) in shelf_set
        normalized.append(item)
    return normalized


@router.get("/history")
def get_chat_history_endpoint(
    request: Request,
    user_id: int = Query(..., description="用户 ID"),
    session_id: str | None = Query(None, description="可选会话 ID"),
) -> dict:
    require_reader(request, user_id)
    db_path = request.app.state.db_path
    if db.get_user(user_id, db_path=db_path) is None:
        raise HTTPException(status_code=404, detail=f"用户不存在: user_id={user_id}")
    resolved_session, messages = db.get_chat_history(
        user_id=user_id,
        session_id=session_id,
        db_path=db_path,
    )
    return {
        "user_id": user_id,
        "session_id": resolved_session,
        "messages": messages,
    }


@router.post("", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest, request: Request) -> ChatResponse:
    require_reader(request, payload.user_id)
    db_path = request.app.state.db_path
    user = db.get_user(payload.user_id, db_path=db_path)
    if user is None:
        raise HTTPException(status_code=404, detail=f"用户不存在: user_id={payload.user_id}")

    session_id = payload.session_id.strip() or f"sess-user{payload.user_id}-default"
    user_message = payload.message.strip()
    if not user_message:
        raise HTTPException(status_code=422, detail="消息内容不能为空")

    user_profile = db.build_user_profile(payload.user_id, db_path=db_path) if payload.use_profile else None

    if payload.history:
        chat_history = [{"role": h.role, "content": h.content} for h in payload.history]
    else:
        _, recent_msgs = db.get_chat_history(
            user_id=payload.user_id,
            session_id=session_id,
            limit=12,
            db_path=db_path,
        )
        chat_history = [{"role": m["role"], "content": m["content"]} for m in recent_msgs]

    if payload.last_recommended_books:
        last_recommended = [
            {"index": b.index, "id": b.id, "title": b.title}
            for b in payload.last_recommended_books
        ]
    else:
        last_recommended = db.get_last_recommended_books(
            user_id=payload.user_id,
            session_id=session_id,
            db_path=db_path,
        )

    def _cb_get_book_detail(book_id: int) -> dict[str, Any] | None:
        return db.get_book_detail_for_agent(book_id=book_id, db_path=db_path)

    def _cb_add_to_shelf(user_id: int, book_id: int, source: str = "agent") -> dict[str, Any]:
        # 强制使用 source="agent"，避免 Agent 误传其他来源
        res = db.add_to_shelf(user_id=payload.user_id, book_id=book_id, source="agent", db_path=db_path)
        return {
            "book_id": int(res["book_id"]),
            "title": str(res["title"]),
            "action": res["action"],
        }

    db_callbacks = {
        "get_book_detail": _cb_get_book_detail,
        "add_to_shelf": _cb_add_to_shelf,
    }

    run_agent_fn = resolve_run_agent()
    agent_result = run_agent_fn(
        user_id=payload.user_id,
        user_message=user_message,
        use_profile=payload.use_profile,
        user_profile=user_profile,
        chat_history=chat_history,
        last_recommended_books=last_recommended,
        search_engine=request.app.state.search_engine,
        db_callbacks=db_callbacks,
    )

    shelf_set = db.get_user_shelf_book_id_set(payload.user_id, db_path=db_path)
    recommended_books = _normalize_recommended_books(
        agent_result.get("recommended_books") or [],
        shelf_set=shelf_set,
    )
    ask_user = agent_result.get("ask_user")
    shelf_updated = agent_result.get("shelf_updated") or []
    tool_trace = agent_result.get("tool_trace") or []
    used_profile = bool(agent_result.get("used_profile", payload.use_profile and user_profile is not None))
    reply = str(agent_result.get("reply") or "")

    # 持久化本轮 user / assistant 消息
    db.save_chat_message(
        user_id=payload.user_id,
        session_id=session_id,
        role="user",
        content=user_message,
        metadata={"use_profile": payload.use_profile},
        db_path=db_path,
    )
    db.save_chat_message(
        user_id=payload.user_id,
        session_id=session_id,
        role="assistant",
        content=reply,
        metadata={
            "ask_user": ask_user,
            "recommended_books": recommended_books,
            "shelf_updated": shelf_updated,
            "tool_trace": tool_trace,
            "used_profile": used_profile,
        },
        db_path=db_path,
    )

    return ChatResponse(
        session_id=session_id,
        reply=reply,
        ask_user=ask_user,
        recommended_books=recommended_books,
        shelf_updated=shelf_updated,
        tool_trace=tool_trace,
        used_profile=used_profile,
    )
