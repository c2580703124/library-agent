"""Run with python -m unittest backend.test_auth. Uses a fresh temporary database."""
from collections import defaultdict, deque
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from backend import db
from backend.main import app
from backend.routers import users


class ReaderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = str(Path(directory.name) / "test.db")
        db.init_db(self.path)
        with db._managed_conn(self.path) as conn:
            conn.execute("INSERT INTO books(id, title, category) VALUES(10, '读者测试书', '编程')")
        old = getattr(app.state, "db_path", None)
        app.state.db_path = self.path
        self.addCleanup(setattr, app.state, "db_path", old)
        self.api = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                    base_url="http://testserver", headers={"X-Shiye-Client": "web"})
        self.addAsyncCleanup(self.api.aclose)
        self.creds = {"username": "读者甲", "password": secrets.token_hex(12)}
        self.limit = patch.object(users, "_attempts", defaultdict(deque))
        self.limit.start()
        self.addCleanup(self.limit.stop)

    async def register(self):
        res = await self.api.post("/api/auth/register", json=self.creds)
        self.assertEqual(res.status_code, 200)
        self.assertNotIn(self.creds["password"], res.text)
        return res.json()

    async def login(self):
        res = await self.api.post("/api/auth/login", json=self.creds)
        self.assertEqual(res.status_code, 200)
        self.assertIn("HttpOnly", res.headers["set-cookie"])
        self.assertNotIn("recovery_code", res.text)
        return res.json()["user"]["id"]

    async def test_initial_state_and_logout(self):
        self.assertIsNone((await self.api.get("/api/auth/me")).json()["user"])
        self.assertEqual((await self.api.get("/api/users")).status_code, 401)
        self.assertEqual((await self.api.get("/api/shelf?user_id=1")).status_code, 401)
        await self.register()
        self.assertIsNone((await self.api.get("/api/auth/me")).json()["user"])
        uid = await self.login()
        self.assertEqual((await self.api.get("/api/auth/me")).json()["user"]["id"], uid)
        self.assertEqual(len((await self.api.get("/api/users")).json()["users"]), 1)
        self.assertEqual((await self.api.post("/api/auth/logout")).status_code, 200)
        self.assertIsNone((await self.api.get("/api/auth/me")).json()["user"])
        with db._managed_conn(self.path) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM reader_sessions").fetchone()[0], 0)

    async def test_duplicate_legacy_and_invalid(self):
        await self.register()
        for name in ("读者甲", db.DEMO_USERS[0]["username"]):
            r = await self.api.post("/api/users", json={**self.creds, "username": name})
            self.assertEqual(r.status_code, 409)
        r = await self.api.post("/api/users", json={"username": "读者乙"})
        self.assertEqual(r.status_code, 422)
        r = await self.api.post("/api/auth/register", json={**self.creds, "password": "abc123"})
        self.assertEqual(r.status_code, 422)
        self.assertNotIn("abc123", r.text)
        self.api.headers.pop("X-Shiye-Client")
        self.assertEqual((await self.api.post("/api/auth/login", json=self.creds)).status_code, 403)

    async def test_account_isolation(self):
        await self.register()
        uid = await self.login()
        self.assertEqual((await self.api.post("/api/shelf", json={"user_id": uid, "book_id": 10})).status_code, 200)
        self.creds = {"username": "读者乙", "password": secrets.token_hex(12)}
        await self.register()
        other = await self.login()
        self.assertEqual((await self.api.get(f"/api/shelf?user_id={other}")).json()["total"], 0)
        for path in ("shelf", "chat/history", "books/recommendations", "books/search", "books/rankings", "books/10"):
            r = await self.api.get("/api/" + path, params={"user_id": uid})
            self.assertEqual(r.status_code, 403, path)
        for path, body in [("shelf", {"book_id": 10}), ("chat", {"message": "找书", "session_id": "a"})]:
            r = await self.api.post("/api/" + path, json={"user_id": uid, **body})
            self.assertEqual(r.status_code, 403)
        self.assertEqual((await self.api.delete(f"/api/shelf/10?user_id={uid}")).status_code, 403)
        self.assertEqual(db.get_user_shelf_book_ids(uid, self.path), [10])

    async def test_recovery_revokes_sessions(self):
        code = (await self.register())["recovery_code"]
        uid = await self.login()
        self.api.cookies.clear()
        await self.login()
        body = dict(self.creds, password=secrets.token_hex(12), recovery_code=code)
        url = "/api/auth/reset-password"
        invalid = await self.api.post(url, json={**body, "recovery_code": secrets.token_hex()})
        self.assertEqual(invalid.status_code, 400)
        res = await self.api.post(url, json=body)
        self.assertNotEqual(res.json()["recovery_code"], code)
        self.assertEqual((await self.api.post(url, json=body)).status_code, 400)
        self.assertEqual((await self.api.get(f"/api/shelf?user_id={uid}")).status_code, 401)
        self.assertEqual((await self.api.post("/api/auth/login", json=self.creds)).status_code, 401)
        with db._managed_conn(self.path) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM reader_sessions").fetchone()[0], 0)
        self.creds["password"] = body["password"]
        self.assertEqual(await self.login(), uid)

    async def test_expired_session(self):
        await self.register()
        await self.login()
        with db._managed_conn(self.path) as conn:
            conn.execute("UPDATE reader_sessions SET expires_at=0")
        self.assertEqual((await self.api.get("/api/users")).status_code, 401)
