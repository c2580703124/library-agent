"""轻量用户账号路由：GET /api/users、POST /api/users。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from backend import db
from shared.schemas import CreateUserRequest

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("")
def list_users_endpoint(request: Request) -> dict:
    db_path = getattr(request.app.state, "db_path", None)
    return {"users": db.list_users(db_path=db_path)}


@router.post("")
def create_or_get_user_endpoint(payload: CreateUserRequest, request: Request) -> dict:
    username = payload.username.strip()
    if not username:
        raise HTTPException(status_code=422, detail="用户名不能为空或纯空白字符")
    db_path = getattr(request.app.state, "db_path", None)
    user, created = db.get_or_create_user(
        username=username,
        persona=payload.persona,
        db_path=db_path,
    )
    return {"user": user, "created": created}
