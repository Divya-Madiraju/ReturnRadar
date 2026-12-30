"""API integration tests for /api/v1/analytics/customers with RBAC PII verification."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_customer_intelligence_api_endpoints(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=35, num_orders=140, days_back=90)
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    analyst_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@returnradar.io", "password": "AnalystPass#2026"},
    ).json()["access_token"]

    res_admin = client.get(
        "/api/v1/analytics/customers",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert res_admin.status_code == 200
    assert "***@" not in res_admin.json()["customers"][0]["email"]

    res_analyst = client.get(
        "/api/v1/analytics/customers",
        headers={"Authorization": f"Bearer {analyst_tok}"},
    )
    assert res_analyst.status_code == 200
    assert "***@" in res_analyst.json()["customers"][0]["email"]

    cid = res_analyst.json()["customers"][0]["customer_id"]
    hist = client.get(
        f"/api/v1/analytics/customers/{cid}",
        headers={"Authorization": f"Bearer {analyst_tok}"},
    )
    assert hist.status_code == 200
    assert hist.json()["profile"]["customer_id"] == cid
