"""Integration tests for /api/v1/auth endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import AuditLog, User


def test_login_refresh_me_and_logout_flow(
    client: TestClient, admin_user: User, db_session: Session
) -> None:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "admin@returnradar.io"
    assert body["user"]["role"] == "admin"
    assert "admin:users" in body["user"]["permissions"]

    access = body["access_token"]
    refresh = body["refresh_token"]

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["full_name"] == "Platform Admin"

    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref_resp.status_code == 200
    assert ref_resp.json()["access_token"]

    logout_resp = client.post(
        "/api/v1/auth/logout", headers={"Authorization": f"Bearer {access}"}
    )
    assert logout_resp.status_code == 200

    actions = [row.action for row in db_session.query(AuditLog).all()]
    assert "auth.login_success" in actions
    assert "auth.logout" in actions


def test_invalid_login_and_password_rotation(client: TestClient, admin_user: User) -> None:
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    token = login.json()["access_token"]

    change = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "current_password": "AdminPass#2026",
            "new_password": "UpdatedPass#2026",
        },
    )
    assert change.status_code == 200

    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "UpdatedPass#2026"},
    )
    assert relogin.status_code == 200
