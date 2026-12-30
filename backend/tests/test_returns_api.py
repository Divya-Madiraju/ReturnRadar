"""Integration tests for return request creation, policy validation, and transitions."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.models.auth import User


def _admin_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _bootstrap_order(client: TestClient, headers: dict[str, str], days_ago: int = 3) -> dict:
    cat_id = client.post(
        "/api/v1/catalog/categories",
        headers=headers,
        json={"name": f"Gear-{days_ago}", "slug": f"gear-{days_ago}"},
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands",
        headers=headers,
        json={"name": f"Brand-{days_ago}", "slug": f"brand-{days_ago}"},
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers",
        headers=headers,
        json={"code": f"SUP-{days_ago}", "name": "Gear Mfg"},
    ).json()["id"]
    prod_id = client.post(
        "/api/v1/catalog/products",
        headers=headers,
        json={
            "sku": f"GR-{days_ago}",
            "name": "Trail Backpack",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "95.00",
            "unit_cost": "35.00",
        },
    ).json()["id"]
    cust_id = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "external_ref": f"CUST-{days_ago}",
            "email": f"buyer{days_ago}@example.com",
            "full_name": "Jordan Miles",
        },
    ).json()["id"]
    delivered = datetime.now(UTC) - timedelta(days=days_ago)
    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "order_number": f"ORD-{days_ago}",
            "customer_id": cust_id,
            "order_date": (delivered - timedelta(days=2)).isoformat(),
            "delivered_at": delivered.isoformat(),
            "items": [{"product_id": prod_id, "quantity": 2}],
        },
    ).json()
    return order


def test_return_request_lifecycle_and_quantity_guard(client: TestClient, admin_user: User) -> None:
    headers = _admin_headers(client)
    order = _bootstrap_order(client, headers, days_ago=4)
    order_item_id = order["items"][0]["id"]

    created = client.post(
        "/api/v1/returns",
        headers=headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "wrong_size",
            "resolution_type": "refund",
            "items": [
                {
                    "order_item_id": order_item_id,
                    "reason_code": "wrong_size",
                    "quantity": 1,
                    "condition_reported": "unopened",
                }
            ],
        },
    )
    assert created.status_code == 201
    ret_id = created.json()["id"]
    assert created.json()["status"] == "Requested"
    assert created.json()["policy_eligible"] is True

    # Exceeding ordered quantity (1 already returned + 2 requested > 2 ordered) fails
    over_qty = client.post(
        "/api/v1/returns",
        headers=headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "wrong_size",
            "items": [{"order_item_id": order_item_id, "reason_code": "wrong_size", "quantity": 2}],
        },
    )
    assert over_qty.status_code == 422

    # Transition Requested -> Under Review -> Approved
    t1 = client.post(
        f"/api/v1/returns/{ret_id}/transition",
        headers=headers,
        json={"target_status": "Under Review", "note": "Checking eligibility"},
    )
    assert t1.status_code == 200
    assert t1.json()["status"] == "Under Review"

    t2 = client.post(
        f"/api/v1/returns/{ret_id}/transition",
        headers=headers,
        json={"target_status": "Approved", "note": "Approved for pickup"},
    )
    assert t2.status_code == 200
    assert t2.json()["approved_at"] is not None

    filtered = client.get("/api/v1/returns?status=Approved&reason_code=wrong_size", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1


def test_out_of_window_return_requires_override_and_logs_violation(
    client: TestClient, admin_user: User
) -> None:
    headers = _admin_headers(client)
    order = _bootstrap_order(client, headers, days_ago=45)
    order_item_id = order["items"][0]["id"]

    blocked = client.post(
        "/api/v1/returns",
        headers=headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "changed_mind",
            "items": [
                {"order_item_id": order_item_id, "reason_code": "changed_mind", "quantity": 1}
            ],
        },
    )
    assert blocked.status_code == 422

    overridden = client.post(
        "/api/v1/returns",
        headers=headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "changed_mind",
            "policy_override_reason": "VIP retention exception",
            "items": [
                {"order_item_id": order_item_id, "reason_code": "changed_mind", "quantity": 1}
            ],
        },
    )
    assert overridden.status_code == 201
    assert overridden.json()["policy_eligible"] is False

    violations = client.get("/api/v1/policies/violations", headers=headers)
    assert violations.status_code == 200
    assert len(violations.json()) == 1
