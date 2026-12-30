"""API tests for /api/v1/analytics/trends and /api/v1/dashboard/overview."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_trends_and_overview_dashboard_endpoints(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=160, days_back=120)
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    trends = client.get("/api/v1/analytics/trends?granularity=weekly", headers=headers)
    assert trends.status_code == 200
    assert trends.json()["granularity"] == "weekly"
    assert len(trends.json()["series"]) >= 3

    dash = client.get("/api/v1/dashboard/overview", headers=headers)
    assert dash.status_code == 200
    kpis = dash.json()["kpis"]
    assert kpis["total_orders"] == 160
    assert kpis["total_returned_orders"] > 0
    assert kpis["overall_return_rate_pct"] > 0
    assert kpis["most_returned_category"] != "N/A"
    assert kpis["highest_return_product"] != "N/A"
    assert kpis["most_common_return_reason"] != "N/A"

    # Filtered dashboard responds directly to sales_channel query param
    filtered_dash = client.get(
        "/api/v1/dashboard/overview?sales_channel=web_store", headers=headers
    )
    assert filtered_dash.status_code == 200
    assert filtered_dash.json()["kpis"]["total_orders"] < kpis["total_orders"]
