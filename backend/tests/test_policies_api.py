"""Integration tests for return policy management API endpoints."""

from fastapi.testclient import TestClient

from app.models.auth import User


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_policies_api_crud_evaluate_and_rbac(client: TestClient, admin_user: User) -> None:
    admin_headers = _login(client, "admin@returnradar.io", "AdminPass#2026")

    client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "analyst_pol@returnradar.io",
            "full_name": "Policy Analyst",
            "password": "AnalystPass#2026",
            "role_name": "analyst",
        },
    )
    analyst_headers = _login(client, "analyst_pol@returnradar.io", "AnalystPass#2026")

    # Analyst cannot mutate policies
    forbidden = client.post(
        "/api/v1/policies",
        headers=analyst_headers,
        json={"name": "Blocked", "scope": "global", "return_window_days": 10},
    )
    assert forbidden.status_code == 403

    created = client.post(
        "/api/v1/policies",
        headers=admin_headers,
        json={
            "name": "Standard 30-Day Return",
            "scope": "global",
            "return_window_days": 30,
            "restocking_fee_pct": "5.00",
        },
    )
    assert created.status_code == 201
    pol_id = created.json()["id"]

    updated = client.patch(
        f"/api/v1/policies/{pol_id}",
        headers=admin_headers,
        json={"return_window_days": 45, "change_reason": "Seasonal extension"},
    )
    assert updated.status_code == 200
    assert updated.json()["active_version"] == 2

    versions = client.get(f"/api/v1/policies/{pol_id}/versions", headers=analyst_headers)
    assert versions.status_code == 200
    assert len(versions.json()) == 2

    # Create a sample product and test /evaluate
    cat_id = client.post(
        "/api/v1/catalog/categories",
        headers=admin_headers,
        json={"name": "Home", "slug": "home"},
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands",
        headers=admin_headers,
        json={"name": "Hearth", "slug": "hearth"},
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers",
        headers=admin_headers,
        json={"code": "SUP-HR", "name": "Hearth Mfg"},
    ).json()["id"]
    prod_id = client.post(
        "/api/v1/catalog/products",
        headers=admin_headers,
        json={
            "sku": "HR-MUG-1",
            "name": "Ceramic Mug Set",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "38.00",
            "unit_cost": "12.00",
        },
    ).json()["id"]

    eval_ok = client.post(
        "/api/v1/policies/evaluate",
        headers=analyst_headers,
        json={
            "product_id": prod_id,
            "resolution_type": "refund",
            "days_since_delivery": 20,
            "condition_reported": "unopened",
        },
    )
    assert eval_ok.status_code == 200
    assert eval_ok.json()["eligible"] is True
    assert eval_ok.json()["return_window_days"] == 45
