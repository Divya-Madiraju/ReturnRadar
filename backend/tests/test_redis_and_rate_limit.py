"""Tests for Redis JSON cache client and sliding-window rate limiter."""

import fakeredis
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.rate_limit import RateLimiter
from app.core.redis_client import (
    CacheClient,
    cache_client,
    invalidate_analytics_cache,
    make_cache_key,
)
from app.main import create_app
from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_cache_client_with_fakeredis() -> None:
    fake = fakeredis.FakeRedis(decode_responses=True)
    cache = CacheClient(client=fake, default_ttl=60)

    key = make_cache_key("overview", {"category": "Apparel", "days": 30})
    assert cache.get_json(key) is None
    assert cache.set_json(key, {"return_rate": 0.142}) is True
    assert cache.get_json(key) == {"return_rate": 0.142}

    val, hit = cache.get_or_set_json(key, lambda: {"return_rate": 0.999})
    assert hit is True
    assert val == {"return_rate": 0.142}

    removed = cache.delete_prefix("rr:overview")
    assert removed == 1
    assert cache.get_json(key) is None


def test_dashboard_overview_redis_caching_and_invalidation(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=20, num_orders=80, days_back=60)
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    fake = fakeredis.FakeRedis(decode_responses=True)
    cache_client.set_client(fake)
    try:
        first = client.get("/api/v1/dashboard/overview", headers=headers)
        assert first.status_code == 200
        assert first.headers["X-Cache"] == "MISS"

        second = client.get("/api/v1/dashboard/overview", headers=headers)
        assert second.status_code == 200
        assert second.headers["X-Cache"] == "HIT"
        assert second.json() == first.json()

        cleared = invalidate_analytics_cache()
        assert cleared >= 1

        third = client.get("/api/v1/dashboard/overview", headers=headers)
        assert third.status_code == 200
        assert third.headers["X-Cache"] == "MISS"
    finally:
        cache_client.set_client(None)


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
