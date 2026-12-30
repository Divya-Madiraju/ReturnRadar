"""API integration tests for /api/v1/risk-assessments endpoints."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_risk_assessments_scan_and_investigation_workflow(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=45, num_orders=220, days_back=150)

    analyst_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@returnradar.io", "password": "AnalystPass#2026"},
    ).json()["access_token"]
    inspector_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "inspector@returnradar.io", "password": "InspectPass#2026"},
    ).json()["access_token"]

    an_headers = {"Authorization": f"Bearer {analyst_tok}"}
    ins_headers = {"Authorization": f"Bearer {inspector_tok}"}

    # QC inspector lacks risk:investigate / ml:run
    assert client.get("/api/v1/risk-assessments", headers=ins_headers).status_code == 403
    assert client.post("/api/v1/risk-assessments/scan", headers=ins_headers).status_code == 403

    scan = client.post("/api/v1/risk-assessments/scan", headers=an_headers)
    assert scan.status_code == 200
    assert scan.json()["customers_evaluated"] > 0

    listed = client.get("/api/v1/risk-assessments", headers=an_headers)
    assert listed.status_code == 200
    body = listed.json()
    if body["total"] == 0:
        return

    first = body["items"][0]
    if first["subject_type"] == "customer" and "email" in first["subject"]:
        assert "***@" in first["subject"]["email"]

    # Non-existent ID returns 404
    assert (
        client.patch(
            f"/api/v1/risk-assessments/{uuid.uuid4()}",
            headers=an_headers,
            json={"investigation_status": "under_review"},
        ).status_code
        == 404
    )

    updated = client.patch(
        f"/api/v1/risk-assessments/{first['id']}",
        headers=an_headers,
        json={
            "investigation_status": "resolved",
            "resolution_notes": "Verified legitimate warranty batch exchange.",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["investigation_status"] == "resolved"
    assert updated.json()["resolution_notes"] == "Verified legitimate warranty batch exchange."

    res_filtered = client.get(
        "/api/v1/risk-assessments?investigation_status=resolved", headers=an_headers
    )
    assert res_filtered.status_code == 200
    assert res_filtered.json()["total"] == 1
