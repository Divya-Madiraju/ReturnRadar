"""API integration tests for /api/v1/analytics/products endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_product_analytics_endpoints(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=35, num_orders=150, days_back=90)
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/v1/analytics/products", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["highest_return_products"]) >= 1
    assert len(body["category_comparisons"]) >= 3

    pid = body["highest_return_products"][0]["product_id"]
    drill = client.get(f"/api/v1/analytics/products/{pid}", headers=headers)
    assert drill.status_code == 200
    assert drill.json()["summary"]["product_id"] == pid
