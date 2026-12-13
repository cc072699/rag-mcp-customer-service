from __future__ import annotations

import hashlib
import hmac
import logging
import threading
import time
import uuid
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from backend.app.core.config import get_settings

logger = logging.getLogger("shenyu.access")

TOKEN_TTL_SECONDS = 12 * 3600

# Paths that require an authenticated operator once ADMIN_PASSWORD is configured.
PROTECTED_PREFIXES = (
    "/api/admin",
    "/api/tickets",
    "/api/knowledge",
    "/api/settings",
    "/api/mcp",
    "/api/integrations",
    "/api/logs",
    "/api/analytics",
    "/api/eval",
    "/api/health/deep",
    "/mcp",
)

# Chat endpoints throttled per client IP and per session.
RATE_LIMITED_PATHS = ("/api/chat", "/api/chat/stream")


def _secret() -> bytes:
    pwd = get_settings().admin_password
    return hashlib.sha256(f"shenyu-admin::{pwd}".encode("utf-8")).digest()


def issue_token(ttl: int = TOKEN_TTL_SECONDS) -> str:
    exp = int(time.time()) + ttl
    sig = hmac.new(_secret(), str(exp).encode(), hashlib.sha256).hexdigest()
    return f"{exp}.{sig}"


def verify_token(token: str) -> bool:
    pwd = get_settings().admin_password
    if not pwd or not token:
        return False
    # Raw password doubles as a static API key for machine clients (MCP / scripts).
    if hmac.compare_digest(token, pwd):
        return True
    try:
        exp_s, sig = token.split(".", 1)
        if int(exp_s) < time.time():
            return False
        expect = hmac.new(_secret(), exp_s.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expect)
    except Exception:
        return False


def check_password(password: str) -> bool:
    pwd = get_settings().admin_password
    return bool(pwd) and hmac.compare_digest(password or "", pwd)


def extract_token(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.headers.get("x-admin-token", "").strip()


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.time()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            if len(self._hits) > 5000:  # opportunistic cleanup, keeps memory bounded on 2C2G
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > window]:
                    self._hits.pop(k, None)
            return True


limiter = SlidingWindowLimiter()


class SecurityMiddleware(BaseHTTPMiddleware):
    """Admin auth gate + chat rate limit + request id / access log + security headers."""

    async def dispatch(self, request: Request, call_next):
        t0 = time.perf_counter()
        path = request.url.path
        settings = get_settings()
        req_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        client_ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
                     or (request.client.host if request.client else "unknown"))

        response: Response
        if (
            settings.admin_password
            and request.method != "OPTIONS"
            and any(path == p or path.startswith(p + "/") for p in PROTECTED_PREFIXES)
            and not verify_token(extract_token(request))
        ):
            response = JSONResponse({"detail": "未登录或登录已过期，请先登录运营后台"}, status_code=401)
        elif request.method == "POST" and path in RATE_LIMITED_PATHS and not limiter.allow(
            f"ip:{client_ip}", settings.chat_rate_limit_per_min
        ):
            response = JSONResponse(
                {"detail": f"咨询过于频繁（每分钟最多 {settings.chat_rate_limit_per_min} 条），请稍后再试"},
                status_code=429,
            )
        else:
            response = await call_next(request)

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if path.startswith("/api/"):
            logger.info(
                "%s %s %s %dms ip=%s rid=%s",
                request.method,
                path,
                response.status_code,
                int((time.perf_counter() - t0) * 1000),
                client_ip,
                req_id,
            )
        return response
