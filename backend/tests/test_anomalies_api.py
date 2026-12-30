"""API integration tests for /api/v1/anomalies scan, filter, and status triage endpoints."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_anomalies_scan_filter_and_triage_workflow(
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

    # Inspector lacks ml:run permission for triggering anomaly scan
    assert client.post("/api/v1/anomalies/scan", headers=ins_headers).status_code == 403

    scan = client.post("/api/v1/anomalies/scan", headers=an_headers)
    assert scan.status_code == 200
    assert scan.json()["scanned_returns"] > 0
    assert scan.json()["anomalies_detected_or_updated"] >= 1

    listed = client.get("/api/v1/anomalies?status=open", headers=an_headers)
    assert listed.status_code == 200
    payload = listed.json()
    assert payload["total"] >= 1
    assert payload["open_count"] == payload["total"]
    first = payload["items"][0]

    # Inspector cannot transition anomaly investigation status
    assert (
        client.patch(
            f"/api/v1/anomalies/{first['id']}/status",
            headers=ins_headers,
            json={"status": "acknowledged"},
        ).status_code
        == 403
    )

    # Unknown anomaly ID returns 404
    assert (
        client.patch(
            f"/api/v1/anomalies/{uuid.uuid4()}/status",
            headers=an_headers,
            json={"status": "acknowledged"},
        ).status_code
        == 404
    )

    updated = client.patch(
        f"/api/v1/anomalies/{first['id']}/status",
        headers=an_headers,
        json={"status": "investigating", "notes": "Escalated to supplier QA team"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "investigating"
    assert updated.json()["details"]["analyst_notes"] == "Escalated to supplier QA team"
    assert updated.json()["acknowledged_by_user_id"] is not None

    filtered_inv = client.get("/api/v1/anomalies?status=investigating", headers=an_headers)
    assert filtered_inv.status_code == 200
    assert filtered_inv.json()["total"] == 1
    assert filtered_inv.json()["open_count"] == payload["open_count"] - 1
