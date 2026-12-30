"""Integration tests for user, role, and audit log administration endpoints."""

from fastapi.testclient import TestClient

from app.models.auth import User


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def test_admin_user_lifecycle_roles_and_audit(client: TestClient, admin_user: User) -> None:
    admin_token = _login(client, "admin@returnradar.io", "AdminPass#2026")
    headers = {"Authorization": f"Bearer {admin_token}"}

    roles_resp = client.get("/api/v1/admin/roles", headers=headers)
    assert roles_resp.status_code == 200
    role_names = {r["name"] for r in roles_resp.json()}
    assert {"admin", "analyst", "qc_inspector", "viewer"} <= role_names

    created = client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "email": "analyst1@returnradar.io",
            "full_name": "Lead Analyst",
            "password": "AnalystPass#2026",
            "role_name": "analyst",
            "department": "Intelligence",
        },
    )
    assert created.status_code == 201
    user_id = created.json()["id"]
    assert created.json()["role"] == "analyst"

    # Analyst cannot access admin endpoints
    analyst_token = _login(client, "analyst1@returnradar.io", "AnalystPass#2026")
    forbidden = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert forbidden.status_code == 403

    # Update analyst to return_manager
    updated = client.patch(
        f"/api/v1/admin/users/{user_id}",
        headers=headers,
        json={"role_name": "return_manager", "is_active": True},
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "return_manager"

    # Self deactivation is blocked
    self_block = client.patch(
        f"/api/v1/admin/users/{admin_user.id}",
        headers=headers,
        json={"is_active": False},
    )
    assert self_block.status_code == 400

    audit_resp = client.get("/api/v1/admin/audit-logs?action=admin.", headers=headers)
    assert audit_resp.status_code == 200
    assert audit_resp.json()["total"] >= 2
