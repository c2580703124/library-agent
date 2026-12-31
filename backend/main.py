"""AI Agent 智能图书馆推荐平台 FastAPI 应用入口。"""

from __future__ import annotations

import logging
import mimetypes
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

# Windows 注册表可能缺少 .webp MIME 映射，确保 /covers/*.webp 返回 image/webp
mimetypes.add_type("image/webp", ".webp")

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.exception_handlers import request_validation_exception_handler

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env")

from backend import db  # noqa: E402
from backend.fallbacks import create_search_engine  # noqa: E402
from backend.routers import books, chat, shelf, users  # noqa: E402
from shared.constants import DEFAULT_DEEPSEEK_MODEL, DEFAULT_EMBEDDING_MODEL  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    load_dotenv(REPO_ROOT / ".env")
    db_path = db.prepare_runtime_db()
    vectors_path = db.get_vectors_path()
    book_id_map_path = db.get_book_id_map_path()

    db.init_db(db_path)
    app.state.db_path = db_path
    app.state.search_engine = create_search_engine(
        db_path=db_path,
        vectors_path=vectors_path,
        book_id_map_path=book_id_map_path,
    )
    logger.info(
        "后端启动完成: db=%s, books=%d, vectors_loaded=%s, als_available=%s",
        db_path,
        db.get_book_count(db_path),
        getattr(app.state.search_engine, "vectors_loaded", False),
        getattr(app.state.search_engine, "als_available", False),
    )
    yield


app = FastAPI(
    title="AI Agent 智能图书馆推荐平台 API",
    version="2.2.0",
    lifespan=lifespan,
)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # 口令和恢复码不能出现在校验错误的 input 或原始请求体中。
    if request.url.path.startswith(("/api/auth/", "/api/users")):
        return JSONResponse(status_code=422, content={"detail": "请检查用户名、密码长度和必填项"})
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def private_api(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    # 跨源表单不能构造该请求头。允许的前端来源由 CORS 白名单控制。
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get("X-Shiye-Client") != "web":
        return JSONResponse(status_code=403, content={"detail": "请求来源无效"})
    if request.headers.get("sec-fetch-site") == "cross-site" and request.method != "OPTIONS":
        return JSONResponse(status_code=403, content={"detail": "不接受跨站请求"})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=db.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

covers_dir = db.get_covers_dir()
if covers_dir.is_dir():
    app.mount("/covers", StaticFiles(directory=str(covers_dir)), name="covers")
    logger.info("已挂载本地封面静态目录: /covers -> %s", covers_dir)
else:
    logger.warning(
        "警告：未找到本地封面目录 %s，/covers 静态路由未挂载（不阻断服务启动）",
        covers_dir,
    )

app.include_router(users.router)
app.include_router(books.router)
app.include_router(shelf.router)
app.include_router(chat.router)


@app.get("/api/health", tags=["system"])
def health_check(request: Request) -> dict:
    db_path = getattr(request.app.state, "db_path", db.get_db_path())
    engine = getattr(request.app.state, "search_engine", None)
    vectors_loaded = bool(getattr(engine, "vectors_loaded", False)) if engine is not None else False
    vector_count = int(getattr(engine, "vector_count", 0)) if engine is not None else 0
    if vectors_loaded and vector_count == 0:
        book_vecs = getattr(engine, "book_vecs", None)
        if book_vecs is not None and hasattr(book_vecs, "shape"):
            vector_count = int(book_vecs.shape[0])
    als_available = bool(getattr(engine, "als_available", False)) if engine is not None else False
    if not als_available:
        try:
            als_available = db.has_als_recommendations(db_path)
        except Exception:
            als_available = False

    return {
        "status": "ok",
        "book_count": db.get_book_count(db_path),
        "vectors_loaded": vectors_loaded,
        "vector_count": vector_count,
        "als_available": als_available,
        "llm_model": os.getenv("DEEPSEEK_MODEL", DEFAULT_DEEPSEEK_MODEL),
        "embedding_model": os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL),
    }
