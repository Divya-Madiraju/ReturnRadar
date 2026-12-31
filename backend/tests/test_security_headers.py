"""Tests for HTTP security headers, cache directives, and injection-safe validation."""

from fastapi.testclient import TestClient

from app.models.auth import User


def test_security_headers_present_on_responses(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "geolocation=()" in resp.headers["Permissions-Policy"]


def test_auth_and_admin_routes_enforce_no_store_cache_control(
    client: TestClient, admin_user: User
) -> None:
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    assert login_resp.status_code == 200
    assert login_resp.headers["Cache-Control"] == "no-store"
    assert login_resp.headers["Pragma"] == "no-cache"

    token = login_resp.json()["access_token"]
    admin_resp = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.headers["Cache-Control"] == "no-store"


def test_malformed_uuid_and_sqli_like_params_return_422_cleanly(
    client: TestClient, admin_user: User
) -> None:
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    bad_uuid = client.get("/api/v1/returns/' OR 1=1;--", headers=headers)
    assert bad_uuid.status_code == 422

    bad_filter = client.get(
        "/api/v1/analytics/products?category_id='; DROP TABLE products;--",
        headers=headers,
    )
    assert bad_filter.status_code == 422
