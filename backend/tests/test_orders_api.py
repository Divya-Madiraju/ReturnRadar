"""Integration tests for customer PII masking and order creation/filtering endpoints."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.models.auth import User


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_customer_pii_and_order_lifecycle(client: TestClient, admin_user: User) -> None:
    admin_headers = _login(client, "admin@returnradar.io", "AdminPass#2026")

    # Create analyst user to verify PII masking
    client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "viewer1@returnradar.io",
            "full_name": "Viewer User",
            "password": "ViewerPass#2026",
            "role_name": "viewer",
        },
    )
    viewer_headers = _login(client, "viewer1@returnradar.io", "ViewerPass#2026")

    # Create catalog entity for order item
    cat_id = client.post(
        "/api/v1/catalog/categories",
        headers=admin_headers,
        json={"name": "Apparel", "slug": "apparel"},
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands",
        headers=admin_headers,
        json={"name": "NorthWear", "slug": "northwear"},
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers",
        headers=admin_headers,
        json={"code": "SUP-NW", "name": "NorthWear Textiles"},
    ).json()["id"]
    prod_id = client.post(
        "/api/v1/catalog/products",
        headers=admin_headers,
        json={
            "sku": "NW-JKT-01",
            "name": "Alpine Shell Jacket",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "150.00",
            "unit_cost": "55.00",
        },
    ).json()["id"]

    cust = client.post(
        "/api/v1/customers",
        headers=admin_headers,
        json={
            "external_ref": "CUST-1001",
            "email": "claire.bennett@example.com",
            "full_name": "Claire Bennett",
            "phone": "+1-206-555-0199",
            "segment": "vip",
        },
    )
    assert cust.status_code == 201
    cust_id = cust.json()["id"]
    assert cust.json()["email"] == "claire.bennett@example.com"

    # Viewer sees masked customer email & phone
    masked_list = client.get("/api/v1/customers", headers=viewer_headers)
    assert masked_list.status_code == 200
    assert masked_list.json()["items"][0]["email"] == "cl***@example.com"
    assert masked_list.json()["items"][0]["phone"] == "***-***-0199"

    now = datetime.now(UTC)
    order = client.post(
        "/api/v1/orders",
        headers=admin_headers,
        json={
            "order_number": "ORD-2026-001",
            "customer_id": cust_id,
            "sales_channel": "mobile_app",
            "order_date": (now - timedelta(days=5)).isoformat(),
            "delivered_at": (now - timedelta(days=1)).isoformat(),
            "items": [
                {
                    "product_id": prod_id,
                    "quantity": 2,
                    "discount_amount": "20.00",
                    "size_ordered": "M",
                }
            ],
        },
    )
    assert order.status_code == 201
    body = order.json()
    assert body["total_amount"] == "280.00"
    assert body["delivery_duration_days"] == 4
    assert len(body["items"]) == 1

    fetched = client.get(f"/api/v1/orders/{body['id']}", headers=viewer_headers)
    assert fetched.status_code == 200
    assert fetched.json()["order_number"] == "ORD-2026-001"
