"""Integration tests for catalog, supplier, warehouse, and inventory endpoints."""

from fastapi.testclient import TestClient

from app.models.auth import User


def _admin_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_catalog_product_and_inventory_workflow(client: TestClient, admin_user: User) -> None:
    headers = _admin_headers(client)

    cat = client.post(
        "/api/v1/catalog/categories",
        headers=headers,
        json={"name": "Footwear", "slug": "footwear", "default_return_window_days": 30},
    )
    assert cat.status_code == 201
    cat_id = cat.json()["id"]

    brand = client.post(
        "/api/v1/catalog/brands",
        headers=headers,
        json={"name": "StrideLab", "slug": "stridelab", "quality_tier": "premium"},
    )
    assert brand.status_code == 201
    brand_id = brand.json()["id"]

    sup = client.post(
        "/api/v1/catalog/suppliers",
        headers=headers,
        json={"code": "SUP-01", "name": "Apex Footwear Mfg", "lead_time_days": 10},
    )
    assert sup.status_code == 201
    sup_id = sup.json()["id"]

    prod = client.post(
        "/api/v1/catalog/products",
        headers=headers,
        json={
            "sku": "SL-RUN-100",
            "name": "StrideLab Velocity Runner",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "batch_code": "B-2026-Q4",
            "unit_price": "129.99",
            "unit_cost": "48.00",
        },
    )
    assert prod.status_code == 201
    prod_id = prod.json()["id"]

    wh = client.post(
        "/api/v1/catalog/warehouses",
        headers=headers,
        json={"code": "WH-EAST", "name": "Newark Hub", "city": "Newark", "region": "Northeast"},
    )
    assert wh.status_code == 201
    wh_id = wh.json()["id"]

    inv = client.put(
        "/api/v1/catalog/inventory",
        headers=headers,
        json={
            "product_id": prod_id,
            "warehouse_id": wh_id,
            "available_qty": 250,
            "quarantine_qty": 4,
        },
    )
    assert inv.status_code == 200
    assert inv.json()["available_qty"] == 250

    prods = client.get(
        f"/api/v1/catalog/products?category_id={cat_id}&search=Velocity", headers=headers
    )
    assert prods.status_code == 200
    assert prods.json()["total"] == 1
    assert prods.json()["items"][0]["sku"] == "SL-RUN-100"
