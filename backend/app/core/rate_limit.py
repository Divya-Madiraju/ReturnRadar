"""Sliding-window API rate limiter backed by Redis or in-memory fallback."""

import time
from collections import defaultdict, deque

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.logging import get_logger

logger = get_logger("returnradar.ratelimit")


class RateLimiter:
    """Fixed-window counter supporting Redis INCR/EXPIRE and in-memory fallback."""

    def __init__(self, limit_per_minute: int, redis_client: Redis | None = None) -> None:
        self.limit_per_minute = limit_per_minute
        self._redis = redis_client
        self._memory_buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, remaining_quota) for the given client identifier."""
        if self.limit_per_minute <= 0:
            return True, 0

        if self._redis is not None:
            bucket = int(time.time() // 60)
            redis_key = f"rr:rl:{key}:{bucket}"
            try:
                count = int(self._redis.incr(redis_key))
                if count == 1:
                    self._redis.expire(redis_key, 65)
                remaining = max(0, self.limit_per_minute - count)
                return count <= self.limit_per_minute, remaining
            except RedisError as exc:
                logger.debug("Rate limiter falling back to memory: %s", exc)

        now = time.monotonic()
        window_start = now - 60.0
        q = self._memory_buckets[key]
        while q and q[0] < window_start:
            q.popleft()
        if len(q) >= self.limit_per_minute:
            return False, 0
        q.append(now)
        return True, max(0, self.limit_per_minute - len(q))


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware enforcing per-client request rate limits."""

    def __init__(self, app, limiter: RateLimiter) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.url.path in ("/health", "/api/v1/health"):
            return await call_next(request)

        client_host = request.client.host if request.client else "unknown"
        allowed, remaining = self.limiter.check(client_host)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
                headers={"Retry-After": "60", "X-RateLimit-Remaining": "0"},
            )
        response = await call_next(request)
        if self.limiter.limit_per_minute > 0:
            response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
