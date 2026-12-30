"""Unit and API tests for refund calculations, restocking fees, and duplicate guards."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.models.auth import User


def _admin_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_refund_calculation_with_policy_restocking_and_duplicate_guard(
    client: TestClient, admin_user: User
) -> None:
    headers = _admin_headers(client)

    cat_id = client.post(
        "/api/v1/catalog/categories",
        headers=headers,
        json={"name": "Audio", "slug": "audio"},
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands",
        headers=headers,
        json={"name": "Sonic", "slug": "sonic"},
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers",
        headers=headers,
        json={"code": "SUP-SN", "name": "Sonic Mfg"},
    ).json()["id"]
    prod_id = client.post(
        "/api/v1/catalog/products",
        headers=headers,
        json={
            "sku": "SN-200",
            "name": "Sonic Earbuds",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "200.00",
            "unit_cost": "70.00",
        },
    ).json()["id"]

    # Create category policy with 10% restocking fee
    client.post(
        "/api/v1/policies",
        headers=headers,
        json={
            "name": "Audio 10% Restocking",
            "scope": "category",
            "category_id": cat_id,
            "return_window_days": 30,
            "restocking_fee_pct": "10.00",
        },
    )

    cust_id = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "external_ref": "CUST-REF-1",
            "email": "refund@example.com",
            "full_name": "Sam Patel",
        },
    ).json()["id"]

    delivered = datetime.now(UTC) - timedelta(days=2)
    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "order_number": "ORD-REF-1",
            "customer_id": cust_id,
            "order_date": (delivered - timedelta(days=2)).isoformat(),
            "delivered_at": delivered.isoformat(),
            "items": [{"product_id": prod_id, "quantity": 1}],
        },
    ).json()

    ret = client.post(
        "/api/v1/returns",
        headers=headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "changed_mind",
            "items": [
                {
                    "order_item_id": order["items"][0]["id"],
                    "reason_code": "changed_mind",
                    "quantity": 1,
                }
            ],
        },
    ).json()

    refund = client.post(
        f"/api/v1/returns/{ret['id']}/refunds",
        headers=headers,
        json={"shipping_deducted": "5.00", "processing_cost": "4.50"},
    )
    assert refund.status_code == 201
    body = refund.json()
    assert Decimal(body["restocking_fee"]) == Decimal("20.00")
    assert Decimal(body["amount"]) == Decimal("175.00")
    assert body["status"] == "completed"

    # Duplicate refund rejected
    dup = client.post(
        f"/api/v1/returns/{ret['id']}/refunds",
        headers=headers,
        json={"shipping_deducted": "0.00"},
    )
    assert dup.status_code == 409

    listed = client.get(f"/api/v1/returns/{ret['id']}/refunds", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
