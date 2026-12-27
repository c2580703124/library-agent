"""前后端及模块间共享的 Pydantic v2 数据模型（严格对应 docs/02-api-contract.md）。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class BookCard(BaseModel):
    index: int | None = None
    id: int
    title: str
    author: str = "未知作者"
    publisher: str = ""
    publish_year: int | None = None
    rating: float = 0.0
    rating_count: int = 0
    weighted_score: float = 0.0
    category: str
    tags: list[str] = Field(default_factory=list)
    summary: str = ""
    cover_url: str | None = None
    in_shelf: bool | None = None
    match_score: float | None = None
    reason: str | None = None


class BookDetail(BookCard):
    price: str = ""


class UserInfo(BaseModel):
    id: int
    username: str
    persona: str = ""
    shelf_count: int = 0
    created_at: str = ""


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=32)
    persona: str = Field(default="", max_length=120)


class AskUserPayload(BaseModel):
    question: str
    options: list[str] = Field(..., min_length=2, max_length=4)


class ToolTraceItem(BaseModel):
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""


class ShelfUpdateItem(BaseModel):
    book_id: int
    title: str
    action: Literal["added", "already_exists"]


class ShelfAddRequest(BaseModel):
    user_id: int
    book_id: int
    source: Literal["manual", "agent"] = "manual"


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class LastRecommendedBook(BaseModel):
    index: int
    id: int
    title: str


class ChatRequest(BaseModel):
    user_id: int
    session_id: str
    message: str = Field(..., min_length=1, max_length=2000)
    use_profile: bool = True
    history: list[ChatHistoryItem] | None = None
    last_recommended_books: list[LastRecommendedBook] | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    ask_user: AskUserPayload | None = None
    recommended_books: list[BookCard] = Field(default_factory=list)
    shelf_updated: list[ShelfUpdateItem] = Field(default_factory=list)
    tool_trace: list[ToolTraceItem] = Field(default_factory=list)
    used_profile: bool = False
