"""Thread-safe sliding-window rate limiter middleware (login / AI chat / general API)."""

import threading
import time
from collections import defaultdict, deque

from fastapi import status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    def __init__(self, *, prune_interval: int = 256, max_buckets_before_prune: int = 1024) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._ops = 0
        self._prune_interval = prune_interval
        self._max_buckets_before_prune = max_buckets_before_prune

    def _prune_stale(self, now: float, window_seconds: int) -> None:
        cutoff = now - window_seconds
        stale_keys = []
        for key, dq in self._buckets.items():
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if not dq:
                stale_keys.append(key)
        for key in stale_keys:
            del self._buckets[key]

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            self._ops += 1
            if self._ops % self._prune_interval == 0 or len(self._buckets) > self._max_buckets_before_prune:
                self._prune_stale(now, window_seconds)
            dq = self._buckets[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])))
                return False, retry_after
            dq.append(now)
            return True, 0

    def bucket_count(self) -> int:
        with self._lock:
            return len(self._buckets)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
            self._ops = 0


rate_limiter = SlidingWindowRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        settings = get_settings()
        path = request.url.path

        # Static UI files are not rate limited.
        if not path.startswith("/api/") or path.endswith("/health/live") or path.endswith("/health/ready"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        if path.endswith("/auth/login") and request.method == "POST":
            bucket_key = f"login:{client_ip}"
            limit = settings.rate_limit_login_per_min
        elif "/chat/" in path:
            bucket_key = f"chat:{client_ip}"
            limit = settings.rate_limit_chat_per_min
        else:
            bucket_key = f"api:{client_ip}"
            limit = settings.rate_limit_api_per_min

        allowed, retry_after = rate_limiter.allow(bucket_key, limit, window_seconds=60)
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Too many requests; please slow down"},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
