"""API integration tests for /api/v1/recommendations endpoints."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_recommendations_lifecycle_and_rbac(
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

    assert client.post("/api/v1/recommendations/generate", headers=ins_headers).status_code == 403

    gen = client.post("/api/v1/recommendations/generate", headers=an_headers)
    assert gen.status_code == 200
    assert gen.json()["recommendations_generated_or_updated"] >= 4

    listed = client.get("/api/v1/recommendations", headers=an_headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] >= 4
    first = body["items"][0]

    assert (
        client.patch(
            f"/api/v1/recommendations/{first['id']}",
            headers=ins_headers,
            json={"status": "implemented"},
        ).status_code
        == 403
    )

    assert (
        client.patch(
            f"/api/v1/recommendations/{uuid.uuid4()}",
            headers=an_headers,
            json={"status": "implemented"},
        ).status_code
        == 404
    )

    patched = client.patch(
        f"/api/v1/recommendations/{first['id']}",
        headers=an_headers,
        json={"status": "implemented"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "implemented"
    assert patched.json()["assigned_to_user_id"] is not None

    filtered = client.get("/api/v1/recommendations?status=implemented", headers=an_headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
