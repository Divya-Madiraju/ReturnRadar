"""Tests for inventory recovery disposition hooks."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.models.auth import User


def test_inventory_recovery_restock_and_quarantine(
    client: TestClient, admin_user: User
) -> None:
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    cat_id = client.post(
        "/api/v1/catalog/categories", headers=headers, json={"name": "Rec", "slug": "rec"}
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands", headers=headers, json={"name": "RecB", "slug": "recb"}
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers", headers=headers, json={"code": "SUP-REC", "name": "Rec Sup"}
    ).json()["id"]
    prod_id = client.post(
        "/api/v1/catalog/products",
        headers=headers,
        json={
            "sku": "REC-100",
            "name": "Recovery Test Item",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "100.00",
            "unit_cost": "40.00",
        },
    ).json()["id"]
    wh_id = client.post(
        "/api/v1/catalog/warehouses",
        headers=headers,
        json={"code": "WH-REC", "name": "Rec Hub", "city": "Denver", "region": "West"},
    ).json()["id"]
    client.put(
        "/api/v1/catalog/inventory",
        headers=headers,
        json={"product_id": prod_id, "warehouse_id": wh_id, "available_qty": 10},
    )

    cust_id = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"external_ref": "C-REC", "email": "rec@example.com", "full_name": "Rec User"},
    ).json()["id"]
    now = datetime.now(UTC)
    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "order_number": "ORD-REC-1",
            "customer_id": cust_id,
            "order_date": (now - timedelta(days=2)).isoformat(),
            "delivered_at": (now - timedelta(days=1)).isoformat(),
            "items": [{"product_id": prod_id, "quantity": 2}],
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
                    "quantity": 2,
                }
            ],
        },
    ).json()
    ret_item_id = ret["items"][0]["id"]

    rec = client.post(
        "/api/v1/catalog/inventory/recover",
        headers=headers,
        json={
            "return_item_id": ret_item_id,
            "warehouse_id": wh_id,
            "disposition": "restock",
            "condition_grade": "like_new",
        },
    )
    assert rec.status_code == 200
    assert rec.json()["available_qty"] == 12
    assert Decimal(rec.json()["recovery_value"]) == Decimal("184.00")

    quar = client.post(
        "/api/v1/catalog/inventory/recover",
        headers=headers,
        json={
            "return_item_id": ret_item_id,
            "warehouse_id": wh_id,
            "disposition": "repair",
            "condition_grade": "repairable",
        },
    )
    assert quar.status_code == 200
    assert quar.json()["quarantine_qty"] == 2
    assert Decimal(quar.json()["recovery_value"]) == Decimal("76.00")
