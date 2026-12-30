"""API integration tests for /api/v1/analytics/reasons."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_reason_analytics_endpoint(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=35, num_orders=140, days_back=90)
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    unfiltered = client.get("/api/v1/analytics/reasons", headers=headers)
    assert unfiltered.status_code == 200
    data = unfiltered.json()
    assert data["total_returned_units"] > 0
    assert len(data["distribution"]) >= 2

    filtered = client.get("/api/v1/analytics/reasons?sales_channel=web_store", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["total_returned_units"] <= data["total_returned_units"]
