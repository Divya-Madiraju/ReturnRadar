"""Tests for replacement and cross-SKU exchange workflows."""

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


def test_replacement_and_exchange_workflow(client: TestClient, admin_user: User) -> None:
    headers = _admin_headers(client)
    cat_id = client.post(
        "/api/v1/catalog/categories",
        headers=headers,
        json={"name": "Shirts", "slug": "shirts"},
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands",
        headers=headers,
        json={"name": "Loom", "slug": "loom"},
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers",
        headers=headers,
        json={"code": "SUP-LM", "name": "Loom Textiles"},
    ).json()["id"]

    p1 = client.post(
        "/api/v1/catalog/products",
        headers=headers,
        json={
            "sku": "LM-M-BLU",
            "name": "Oxford Shirt M",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "60.00",
            "unit_cost": "22.00",
        },
    ).json()["id"]
    p2 = client.post(
        "/api/v1/catalog/products",
        headers=headers,
        json={
            "sku": "LM-L-NVY",
            "name": "Oxford Shirt L Premium",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "75.00",
            "unit_cost": "26.00",
        },
    ).json()["id"]

    cust_id = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"external_ref": "CUST-EX-1", "email": "ex@example.com", "full_name": "Alex Rivera"},
    ).json()["id"]

    delivered = datetime.now(UTC) - timedelta(days=2)
    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "order_number": "ORD-EX-1",
            "customer_id": cust_id,
            "order_date": (delivered - timedelta(days=2)).isoformat(),
            "delivered_at": delivered.isoformat(),
            "items": [{"product_id": p1, "quantity": 1}],
        },
    ).json()

    ret = client.post(
        "/api/v1/returns",
        headers=headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "wrong_size",
            "resolution_type": "exchange",
            "items": [
                {
                    "order_item_id": order["items"][0]["id"],
                    "reason_code": "wrong_size",
                    "quantity": 1,
                }
            ],
        },
    ).json()

    rep = client.post(
        f"/api/v1/returns/{ret['id']}/replacements",
        headers=headers,
        json={
            "original_product_id": p1,
            "replacement_product_id": p1,
            "quantity": 1,
            "fulfillment_cost": "7.50",
        },
    )
    assert rep.status_code == 201
    assert rep.json()["status"] == "dispatched"

    exc = client.post(
        f"/api/v1/returns/{ret['id']}/exchanges",
        headers=headers,
        json={"original_product_id": p1, "new_product_id": p2, "quantity": 1},
    )
    assert exc.status_code == 201
    assert Decimal(exc.json()["price_difference"]) == Decimal("15.00")
    assert exc.json()["status"] == "completed"
