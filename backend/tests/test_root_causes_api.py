"""API integration tests for /api/v1/root-causes endpoints."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.catalog import Product, ProductCategory
from app.seeds.run_seed import run_full_synthetic_seed


def test_root_causes_api_filtering_and_sku_drilldown(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=190, days_back=120)

    assert client.get("/api/v1/root-causes").status_code == 401

    tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    res = client.get("/api/v1/root-causes", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["dimensions_evaluated"] == 8
    total_unfiltered = body["summary"]["total_returned_units_analyzed"]
    assert total_unfiltered > 0

    cat = db_session.scalar(select(ProductCategory))
    assert cat is not None
    filtered = client.get(f"/api/v1/root-causes?category_id={cat.id}", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["summary"]["total_returned_units_analyzed"] <= total_unfiltered

    prod = db_session.scalar(select(Product))
    assert prod is not None
    sku_rc = client.get(f"/api/v1/root-causes/products/{prod.id}", headers=headers)
    assert sku_rc.status_code == 200
    assert sku_rc.json()["product"]["sku"] == prod.sku
    assert sku_rc.json()["analysis"]["summary"]["dimensions_evaluated"] == 8

    assert (
        client.get(f"/api/v1/root-causes/products/{uuid.uuid4()}", headers=headers).status_code
        == 404
    )
