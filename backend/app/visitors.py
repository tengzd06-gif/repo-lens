import hashlib
import math
import re
import secrets
import threading
import time
from collections import deque

import anyio
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

COOKIE = "repolens_visitor"
HEAVY = {"/api/repos/inspect", "/api/analyze/stream"}


class Limits:
    """Single worker. Global windows bound the queues even with rotating cookies."""

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = deque()
        self.jobs = deque()
        self.busy = False

    def admit(self, ip: str, owner: str, job: bool) -> int:
        with self.lock:
            now = time.monotonic()
            for queue, seconds, total, per_ip, per_owner in (
                (self.requests, 60, 600, 120, 90),
                (self.jobs, 600, 30, 10, 3),
            ):
                if queue is self.jobs:
                    if not job:
                        break
                    if self.busy:
                        return 5
                while queue and now - queue[0][0] >= seconds:
                    queue.popleft()
                for times, limit in (
                    ([t for t, _, _ in queue], total),
                    ([t for t, addr, _ in queue if addr == ip], per_ip),
                    ([t for t, _, key in queue if key == owner], per_owner),
                ):
                    if len(times) >= limit:
                        return math.ceil(times[0] + seconds - now)
                queue.append((now, ip, owner))
            if job:
                self.busy = True
            return 0

    def release(self):
        with self.lock:
            self.busy = False


class VisitorMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.limits = Limits()

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        request = Request(scope)
        if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
            return await JSONResponse({"detail": "请从本站访问。"}, 403)(scope, receive, send)
        token = request.cookies.get(COOKIE, "")
        known = bool(re.fullmatch("[0-9a-f]{64}", token))
        if not known:
            token = secrets.token_hex(32)
        owner = hashlib.sha256(token.encode()).hexdigest()
        request.state.owner_id = owner
        request.state.known = known
        ip = request.client.host if request.client else "unknown"
        job = request.method == "POST" and scope["path"].rstrip("/") in HEAVY
        retry = self.limits.admit(ip, owner, job)
        if retry:
            return await JSONResponse(
                {"detail": f"请求频繁或有任务正在运行，请在 {retry} 秒后重试。"},
                429,
                headers={"Retry-After": str(retry), "Cache-Control": "no-store"},
            )(scope, receive, send)

        async def respond(message: Message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["cache-control"] = "private, no-store"
                if not known:
                    cookie = Response()
                    local = request.url.hostname in {"localhost", "127.0.0.1", "::1", "testserver"}
                    cookie.set_cookie(
                        COOKIE,
                        token,
                        max_age=31536000,
                        path="/api",
                        httponly=True,
                        secure=not local,
                        samesite="strict",
                    )
                    headers.append("set-cookie", cookie.headers["set-cookie"])
            await send(message)

        remaining = 16 * 1024
        deadline = time.monotonic() + 10

        async def read_body() -> Message:
            nonlocal remaining
            if remaining < 0:
                # StreamingResponse listens for disconnect after reading the request.
                return await receive()
            try:
                with anyio.fail_after(max(0, deadline - time.monotonic())):
                    message = await receive()
            except TimeoutError as exc:
                raise HTTPException(408, "请求超时。") from exc
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise HTTPException(413, "请求内容过大。")
            if not message.get("more_body"):
                remaining = -1
            return message

        try:
            await self.app(scope, read_body, respond)
        finally:
            if job:
                self.limits.release()
