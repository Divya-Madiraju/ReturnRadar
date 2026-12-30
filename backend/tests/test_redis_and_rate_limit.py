"""Tests for Redis JSON cache client and sliding-window rate limiter."""

import fakeredis
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.rate_limit import RateLimiter
from app.core.redis_client import CacheClient, make_cache_key
from app.main import create_app


def test_cache_client_with_fakeredis() -> None:
    fake = fakeredis.FakeRedis(decode_responses=True)
    cache = CacheClient(client=fake, default_ttl=60)

    key = make_cache_key("overview", {"category": "Apparel", "days": 30})
    assert cache.get_json(key) is None
    assert cache.set_json(key, {"return_rate": 0.142}) is True
    assert cache.get_json(key) == {"return_rate": 0.142}

    removed = cache.delete_prefix("rr:overview")
    assert removed == 1
    assert cache.get_json(key) is None


def test_rate_limiter_enforces_limit_with_fakeredis_and_middleware() -> None:
    fake = fakeredis.FakeRedis(decode_responses=True)
    limiter = RateLimiter(limit_per_minute=3, redis_client=fake)
    assert limiter.check("client-1") == (True, 2)
    assert limiter.check("client-1") == (True, 1)
    assert limiter.check("client-1") == (True, 0)
    assert limiter.check("client-1") == (False, 0)

    app = create_app(Settings(environment="test", rate_limit_per_minute=2))
    client = TestClient(app)
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    throttled = client.get("/api/v1/auth/me")
    assert throttled.status_code == 429
    assert throttled.headers["Retry-After"] == "60"
