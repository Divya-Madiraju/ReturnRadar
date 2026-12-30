"""API integration tests for /api/v1/analytics/financials RBAC and reporting."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_financial_analytics_api_rbac_and_timeseries(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=35, num_orders=140, days_back=90)
    finance_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "finance@returnradar.io", "password": "FinancePass#2026"},
    ).json()["access_token"]
    inspector_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "inspector@returnradar.io", "password": "InspectPass#2026"},
    ).json()["access_token"]

    # QC inspector does not have financials:read permission
    forbidden = client.get(
        "/api/v1/analytics/financials",
        headers={"Authorization": f"Bearer {inspector_tok}"},
    )
    assert forbidden.status_code == 403

    ok = client.get(
        "/api/v1/analytics/financials?period=weekly",
        headers={"Authorization": f"Bearer {finance_tok}"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["period"] == "weekly"
    assert body["summary"]["net_economic_impact"] >= 0.0
    assert len(body["timeseries"]) >= 3
