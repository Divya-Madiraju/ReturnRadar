"""API tests for /api/v1/logistics endpoints and RBAC guards."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.catalog import Warehouse
from app.models.returns import ReturnRequest
from app.seeds.run_seed import run_full_synthetic_seed


def test_logistics_api_endpoints(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=30, num_orders=120, days_back=90)

    log_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "logistics@returnradar.io", "password": "LogisticsPass#2026"},
    ).json()["access_token"]
    analyst_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@returnradar.io", "password": "AnalystPass#2026"},
    ).json()["access_token"]

    log_headers = {"Authorization": f"Bearer {log_tok}"}
    an_headers = {"Authorization": f"Bearer {analyst_tok}"}

    overview = client.get("/api/v1/logistics", headers=an_headers)
    assert overview.status_code == 200
    assert overview.json()["summary"]["total_shipments"] >= 1
    assert len(overview.json()["courier_performance"]) >= 2

    ret = db_session.query(ReturnRequest).first()
    wh = db_session.query(Warehouse).first()
    assert ret is not None and wh is not None

    # Analyst cannot schedule pickups
    forbidden = client.post(
        "/api/v1/logistics/shipments",
        headers=an_headers,
        json={"return_request_id": str(ret.id), "warehouse_id": str(wh.id), "courier": "FastShip"},
    )
    assert forbidden.status_code == 403

    scheduled = client.post(
        "/api/v1/logistics/shipments",
        headers=log_headers,
        json={"return_request_id": str(ret.id), "warehouse_id": str(wh.id), "courier": "FastShip"},
    )
    assert scheduled.status_code == 201
    sid = scheduled.json()["id"]

    failed = client.patch(
        f"/api/v1/logistics/shipments/{sid}/status",
        headers=log_headers,
        json={"status": "pickup_failed", "failure_reason": "Gate locked"},
    )
    assert failed.status_code == 200
    assert failed.json()["pickup_failed"] is True
