"""书架收藏 CRUD 路由：GET /api/shelf、POST /api/shelf、DELETE /api/shelf/{book_id}。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from backend import db
from backend.routers.users import require_reader
from shared.schemas import ShelfAddRequest

router = APIRouter(prefix="/api/shelf", tags=["shelf"])


@router.get("")
def get_shelf_endpoint(
    request: Request,
    user_id: int = Query(..., description="用户 ID"),
) -> dict:
    require_reader(request, user_id)
    db_path = request.app.state.db_path
    if db.get_user(user_id, db_path=db_path) is None:
        raise HTTPException(status_code=404, detail=f"用户不存在: user_id={user_id}")
    items = db.get_user_shelf(user_id=user_id, db_path=db_path)
    return {
        "user_id": user_id,
        "total": len(items),
        "items": items,
    }


@router.post("")
def add_to_shelf_endpoint(payload: ShelfAddRequest, request: Request) -> dict:
    require_reader(request, payload.user_id)
    db_path = request.app.state.db_path
    try:
        return db.add_to_shelf(
            user_id=payload.user_id,
            book_id=payload.book_id,
            source=payload.source,
            db_path=db_path,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{book_id}")
def remove_from_shelf_endpoint(
    book_id: int,
    request: Request,
    user_id: int = Query(..., description="用户 ID"),
) -> dict:
    require_reader(request, user_id)
    db_path = request.app.state.db_path
    return db.remove_from_shelf(user_id=user_id, book_id=book_id, db_path=db_path)
