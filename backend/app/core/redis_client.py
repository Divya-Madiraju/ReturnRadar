"""Redis caching helper with graceful fallback when Redis is unavailable."""

import hashlib
import json
import time
from collections.abc import Callable
from typing import Any

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("returnradar.cache")


def make_cache_key(namespace: str, payload: dict[str, Any] | None = None) -> str:
    """Build deterministic Redis cache key from namespace and sorted parameters."""
    if not payload:
        return f"rr:{namespace}"
    serialized = json.dumps(payload, sort_keys=True, default=str)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]
    return f"rr:{namespace}:{digest}"


class CacheClient:
    """Thin JSON cache facade over Redis with resilience on connection errors."""

    def __init__(self, client: Redis | None = None, default_ttl: int | None = None) -> None:
        settings = get_settings()
        self._default_ttl = default_ttl or settings.cache_ttl_seconds
        self._client = client
        self._explicit_client = client is not None
        self._unavailable_until = 0.0

    def set_client(self, client: Redis | None) -> None:
        """Override or reset the underlying Redis client (used in testing and shutdown)."""
        self._client = client
        self._explicit_client = client is not None
        self._unavailable_until = 0.0

    def _get_client(self) -> Redis | None:
        if self._client is not None:
            return self._client
        if time.monotonic() < self._unavailable_until:
            return None
        settings = get_settings()
        try:
            self._client = Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )
            return self._client
        except RedisError:
            self._unavailable_until = time.monotonic() + 15.0
            return None

    def get_json(self, key: str) -> Any | None:
        client = self._get_client()
        if client is None:
            return None
        try:
            raw = client.get(key)
            return json.loads(raw) if raw is not None else None
        except (RedisError, json.JSONDecodeError) as exc:
            logger.debug("Cache read skipped for %s: %s", key, exc)
            if not self._explicit_client:
                self._client = None
                self._unavailable_until = time.monotonic() + 15.0
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int | None = None) -> bool:
        client = self._get_client()
        if client is None:
            return False
        try:
            ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl
            client.setex(key, ttl, json.dumps(value, default=str))
            return True
        except RedisError as exc:
            logger.debug("Cache write skipped for %s: %s", key, exc)
            if not self._explicit_client:
                self._client = None
                self._unavailable_until = time.monotonic() + 15.0
            return False

    def get_or_set_json(
        self,
        key: str,
        loader: Callable[[], Any],
        ttl_seconds: int | None = None,
    ) -> tuple[Any, bool]:
        """Return `(value, cache_hit)` from Redis or compute, cache, and return."""
        cached = self.get_json(key)
        if cached is not None:
            return cached, True
        fresh = loader()
        self.set_json(key, fresh, ttl_seconds=ttl_seconds)
        return fresh, False

    def delete_prefix(self, prefix: str) -> int:
        client = self._get_client()
        if client is None:
            return 0
        try:
            keys = list(client.scan_iter(match=f"{prefix}*"))
            if not keys:
                return 0
            return int(client.delete(*keys))
        except RedisError:
            if not self._explicit_client:
                self._client = None
                self._unavailable_until = time.monotonic() + 15.0
            return 0


cache_client = CacheClient()


def invalidate_analytics_cache() -> int:
    """Invalidate cached dashboard and BI analytics keys after write mutations."""
    return cache_client.delete_prefix("rr:analytics:")
