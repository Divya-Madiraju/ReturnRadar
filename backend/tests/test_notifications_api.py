"""API integration tests for /api/v1/notifications and workflow automation logs."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_notifications_evaluate_read_and_workflow_endpoints(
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

    assert client.post("/api/v1/notifications/evaluate", headers=ins_headers).status_code == 403

    ev = client.post("/api/v1/notifications/evaluate", headers=an_headers)
    assert ev.status_code == 200
    assert ev.json()["new_notifications"] >= 3

    listed = client.get("/api/v1/notifications?unread_only=true", headers=an_headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["unread_count"] >= 3
    first_id = body["items"][0]["id"]

    assert (
        client.patch(
            f"/api/v1/notifications/{uuid.uuid4()}/read", headers=an_headers
        ).status_code
        == 404
    )

    marked = client.patch(f"/api/v1/notifications/{first_id}/read", headers=an_headers)
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True

    wf_run = client.post(
        "/api/v1/notifications/workflows/run",
        headers=an_headers,
        json={"workflow_name": "automated_return_summary"},
    )
    assert wf_run.status_code == 200
    assert wf_run.json()["status"] == "completed"

    wf_logs = client.get("/api/v1/notifications/workflows", headers=an_headers)
    assert wf_logs.status_code == 200
    assert wf_logs.json()["total"] >= 2

    read_all = client.post("/api/v1/notifications/read-all", headers=an_headers)
    assert read_all.status_code == 200
    assert client.get("/api/v1/notifications", headers=an_headers).json()["unread_count"] == 0

    sched = client.get("/api/v1/notifications/workflows/schedule", headers=an_headers)
    assert sched.status_code == 200
    assert "alert_rules_evaluation" in sched.json()["workflows"]

    cycle = client.post("/api/v1/notifications/workflows/run-scheduled-cycle", headers=an_headers)
    assert cycle.status_code == 200
    assert cycle.json()["workflows_run"] == 4
    assert cycle.json()["failed_count"] == 0
