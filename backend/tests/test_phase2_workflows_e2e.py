"""End-to-end backend business workflow tests for Phase 2 operations."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from app.models.auth import User


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_complete_order_to_return_to_refund_and_restock_e2e(
    client: TestClient, admin_user: User
) -> None:
    admin_headers = _login(client, "admin@returnradar.io", "AdminPass#2026")

    # Provision dedicated operator accounts
    client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "mgr_e2e@returnradar.io",
            "full_name": "E2E Manager",
            "password": "ManagerPass#2026",
            "role_name": "return_manager",
        },
    )
    mgr_headers = _login(client, "mgr_e2e@returnradar.io", "ManagerPass#2026")

    cat_id = client.post(
        "/api/v1/catalog/categories",
        headers=mgr_headers,
        json={"name": "E2E Jackets", "slug": "e2e-jackets"},
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands",
        headers=mgr_headers,
        json={"name": "E2E Brand", "slug": "e2e-brand"},
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers",
        headers=mgr_headers,
        json={"code": "SUP-E2E", "name": "E2E Textiles"},
    ).json()["id"]
    prod_id = client.post(
        "/api/v1/catalog/products",
        headers=mgr_headers,
        json={
            "sku": "E2E-SKU-1",
            "name": "All-Season Parka",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "180.00",
            "unit_cost": "65.00",
        },
    ).json()["id"]
    wh_id = client.post(
        "/api/v1/catalog/warehouses",
        headers=mgr_headers,
        json={"code": "WH-E2E", "name": "E2E Hub", "city": "Boston", "region": "Northeast"},
    ).json()["id"]
    client.put(
        "/api/v1/catalog/inventory",
        headers=mgr_headers,
        json={"product_id": prod_id, "warehouse_id": wh_id, "available_qty": 40},
    )

    cust_id = client.post(
        "/api/v1/customers",
        headers=mgr_headers,
        json={
            "external_ref": "CUST-E2E-1",
            "email": "customer.e2e@example.com",
            "full_name": "Morgan Lee",
            "segment": "vip",
        },
    ).json()["id"]

    delivered = datetime.now(UTC) - timedelta(days=5)
    order = client.post(
        "/api/v1/orders",
        headers=mgr_headers,
        json={
            "order_number": "ORD-E2E-100",
            "customer_id": cust_id,
            "warehouse_id": wh_id,
            "order_date": (delivered - timedelta(days=2)).isoformat(),
            "delivered_at": delivered.isoformat(),
            "items": [{"product_id": prod_id, "quantity": 1, "size_ordered": "L"}],
        },
    ).json()

    # Classify customer complaint text before registering return
    cls_res = client.post(
        "/api/v1/reasons/classify",
        headers=mgr_headers,
        json={"text": "Parka size L felt too small across the chest"},
    )
    assert cls_res.status_code == 200
    assert cls_res.json()["reason_code"] == "wrong_size"

    # Register return & attach documentation
    ret = client.post(
        "/api/v1/returns",
        headers=mgr_headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "wrong_size",
            "resolution_type": "refund",
            "items": [
                {
                    "order_item_id": order["items"][0]["id"],
                    "reason_code": "wrong_size",
                    "quantity": 1,
                    "condition_reported": "unopened",
                }
            ],
        },
    ).json()
    ret_id = ret["id"]
    ret_item_id = ret["items"][0]["id"]

    # Walk full 10-stage lifecycle to Completed
    for stage in (
        "Under Review",
        "Approved",
        "Pickup Scheduled",
        "In Transit",
        "Received",
        "Inspection Pending",
        "Refund Processing",
    ):
        tr = client.post(
            f"/api/v1/returns/{ret_id}/transition",
            headers=mgr_headers,
            json={"target_status": stage},
        )
        assert tr.status_code == 200

    # Recover stock & issue refund, then complete
    rec = client.post(
        "/api/v1/catalog/inventory/recover",
        headers=mgr_headers,
        json={
            "return_item_id": ret_item_id,
            "warehouse_id": wh_id,
            "disposition": "restock",
            "condition_grade": "like_new",
        },
    )
    assert rec.status_code == 200
    assert rec.json()["available_qty"] == 41

    rfd = client.post(
        f"/api/v1/returns/{ret_id}/refunds",
        headers=mgr_headers,
        json={"shipping_deducted": "0.00", "processing_cost": "4.50"},
    )
    assert rfd.status_code == 201
    assert Decimal(rfd.json()["amount"]) == Decimal("180.00")

    done = client.post(
        f"/api/v1/returns/{ret_id}/transition",
        headers=mgr_headers,
        json={"target_status": "Completed", "note": "Refund settled and inventory restocked"},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "Completed"
    assert len(done.json()["status_history"]) == 9
