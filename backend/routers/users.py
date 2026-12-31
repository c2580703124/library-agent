"""读者注册、登录、找回密码和会话校验。"""
from __future__ import annotations

import hashlib
import secrets
import sqlite3
import threading
import time
import unicodedata
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr, field_validator

from backend import db

router = APIRouter(prefix="/api", tags=["readers"])
COOKIE = "shiye_session"
SESSION_TTL = 12 * 3600


class Login(BaseModel):
    username: str = Field(max_length=64)
    password: SecretStr

    @field_validator("username")
    @classmethod
    def valid_name(cls, name: str) -> str:
        value = unicodedata.normalize("NFKC", name).strip()
        if not 1 <= len(value) <= 32 or not value.isprintable():
            raise ValueError("用户名应为 1 至 32 个可见字符")
        return value

    @field_validator("password")
    @classmethod
    def valid_password(cls, secret: SecretStr) -> SecretStr:
        value = secret.get_secret_value()
        if not 8 <= len(value) <= 128 or not value.strip():
            raise ValueError("密码应为 8 至 128 位，不能全为空格")
        return secret


class Registration(Login):
    persona: str = Field(default="", max_length=120)


class Reset(Login):
    recovery_code: SecretStr


# 单机部署使用进程内滑动窗口，限制耗时的口令校验和账号创建。
_attempts = defaultdict(deque)
_lock = threading.Lock()


def throttle(request: Request) -> None:
    now = time.monotonic()
    key = request.client.host if request.client else "local"
    with _lock:
        for addr in list(_attempts):
            if _attempts[addr][-1] <= now - 60:
                del _attempts[addr]
        queue = _attempts[key]
        while queue and queue[0] <= now - 60:
            queue.popleft()
        if len(queue) >= 30:
            raise HTTPException(429, "尝试过于频繁，请稍后再试")
        queue.append(now)


def _password(secret: SecretStr, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", secret.get_secret_value().encode(), salt, 600_000)


def _digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


def _new_credentials(password: SecretStr):
    salt = secrets.token_bytes(16)
    raw = secrets.token_hex(16).upper()
    code = "-".join(raw[i:i+4] for i in range(0, len(raw), 4))
    return code, (salt, _password(password, salt), _digest(raw))


def _token(request: Request) -> bytes:
    return _digest(request.cookies.get(COOKIE, ""))


def _reader(request: Request) -> int | None:
    if not request.cookies.get(COOKIE):
        return None
    with db._managed_conn(request.app.state.db_path) as conn:
        row = conn.execute(
            "SELECT user_id FROM reader_sessions WHERE token_hash=? AND expires_at>?",
            (_token(request), int(time.time())),
        ).fetchone()
    return row["user_id"] if row else None


def require_reader(request: Request, user_id: int | None = None) -> int:
    uid = _reader(request)
    if uid is None:
        raise HTTPException(401, "请先登录")
    if user_id is not None and user_id != uid:
        raise HTTPException(403, "请使用当前登录的账号")
    return uid


@router.get("/auth/me")
def me(request: Request) -> dict:
    uid = _reader(request)
    return {"user": db.get_user(uid, request.app.state.db_path) if uid else None}


@router.get("/users")
def list_users_endpoint(request: Request) -> dict:
    return {"users": [db.get_user(require_reader(request), request.app.state.db_path)]}


@router.post("/users", dependencies=[Depends(throttle)])
@router.post("/auth/register", dependencies=[Depends(throttle)])
def register(payload: Registration, request: Request) -> dict:
    path = request.app.state.db_path
    code, credentials = _new_credentials(payload.password)
    with db._managed_conn(path) as conn:
        try:
            uid = conn.execute(
                "INSERT INTO users(username, persona) VALUES (?,?)",
                (payload.username, payload.persona.strip()),
            ).lastrowid
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "这个用户名已被使用，请换一个") from exc
        conn.execute(
            "INSERT INTO reader_credentials(user_id,salt,password_hash,recovery_hash) VALUES (?,?,?,?)",
            (uid, *credentials),
        )
    return {"user": db.get_user(uid, path), "created": True, "recovery_code": code}


@router.post("/auth/login", dependencies=[Depends(throttle)])
def login(payload: Login, request: Request, response: Response) -> dict:
    path = request.app.state.db_path
    with db._managed_conn(path) as conn:
        record = conn.execute(
            "SELECT c.* FROM reader_credentials c JOIN users u ON c.user_id=u.id WHERE u.username=?",
            (payload.username,),
        ).fetchone()
        supplied = _password(payload.password, record["salt"] if record else bytes(16))
        if not record or not secrets.compare_digest(supplied, record["password_hash"]):
            raise HTTPException(401, "用户名或密码错误")
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        conn.execute("DELETE FROM reader_sessions WHERE expires_at<=? OR token_hash=?", (now, _token(request)))
        # 同时发生密码重置时，旧凭据不得签发新会话。
        result = conn.execute(
            "INSERT INTO reader_sessions(token_hash,user_id,expires_at) "
            "SELECT ?,user_id,? FROM reader_credentials WHERE user_id=? AND password_hash=?",
            (_digest(token), now + SESSION_TTL, record["user_id"], supplied),
        )
        if not result.rowcount:
            raise HTTPException(401, "请使用新密码重新登录")
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", path="/api")
    return {"user": db.get_user(record["user_id"], path)}


@router.post("/auth/logout")
def logout(request: Request, response: Response) -> dict:
    with db._managed_conn(request.app.state.db_path) as conn:
        conn.execute("DELETE FROM reader_sessions WHERE token_hash=?", (_token(request),))
    response.delete_cookie(COOKIE, path="/api", httponly=True, samesite="strict")
    return {"ok": True}


@router.post("/auth/reset-password", dependencies=[Depends(throttle)])
def reset_password(payload: Reset, request: Request, response: Response) -> dict:
    raw = payload.recovery_code.get_secret_value().strip().replace("-", "").upper()
    old = _digest(raw)
    code, credentials = _new_credentials(payload.password)
    with db._managed_conn(request.app.state.db_path) as conn:
        # 在同一写事务中消费旧恢复码并撤销所有登录。
        result = conn.execute(
            "UPDATE reader_credentials SET salt=?,password_hash=?,recovery_hash=? "
            "WHERE user_id=(SELECT id FROM users WHERE username=?) AND recovery_hash=?",
            (*credentials, payload.username, old),
        )
        if not result.rowcount:
            raise HTTPException(400, "用户名或恢复码不正确，或恢复码已使用")
        uid = conn.execute("SELECT id FROM users WHERE username=?", (payload.username,)).fetchone()[0]
        conn.execute("DELETE FROM reader_sessions WHERE user_id=?", (uid,))
    return {"recovery_code": code}
