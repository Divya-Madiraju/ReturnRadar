"""API integration tests for /api/v1/forecasting endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_forecasting_endpoints_and_dashboard_series(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=160, days_back=120)
    analyst_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@returnradar.io", "password": "AnalystPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {analyst_tok}"}

    run_resp = client.post("/api/v1/forecasting/run?horizon=6", headers=headers)
    assert run_resp.status_code == 200
    assert {"daily", "weekly", "monthly"} <= set(run_resp.json()["summaries"].keys())

    get_resp = client.get("/api/v1/forecasting?granularity=weekly&horizon=6", headers=headers)
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert len(body["forecast"]) == 6
    assert len(body["category_forecasts"]) == 6

    dash = client.get("/api/v1/dashboard/overview", headers=headers)
    assert dash.status_code == 200
    assert len(dash.json()["charts"]["actual_vs_predicted"]) >= 3
