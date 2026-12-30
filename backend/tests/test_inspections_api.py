"""API tests for /api/v1/inspections endpoints, RBAC, defects, and photo upload."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import User
from app.models.returns import ReturnItem
from app.seeds.run_seed import run_full_synthetic_seed


def test_inspections_api_lifecycle_and_photo_upload(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    run_full_synthetic_seed(db_session, num_customers=30, num_orders=120, days_back=90)

    inspector_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "inspector@returnradar.io", "password": "InspectPass#2026"},
    ).json()["access_token"]
    viewer_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]

    ins_headers = {"Authorization": f"Bearer {inspector_tok}"}
    adm_headers = {"Authorization": f"Bearer {viewer_tok}"}

    listed = client.get("/api/v1/inspections", headers=ins_headers)
    assert listed.status_code == 200
    assert listed.json()["summary"]["total_inspections"] >= 1

    ri = db_session.query(ReturnItem).first()
    assert ri is not None

    created = client.post(
        "/api/v1/inspections",
        headers=ins_headers,
        json={
            "return_request_id": str(ri.return_request_id),
            "return_item_id": str(ri.id),
            "condition_grade": "minor_wear",
            "qc_decision": "restock",
            "notes": "Light outer scuffing only",
        },
    )
    assert created.status_code == 201
    insp_id = created.json()["id"]

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    photo = client.post(
        f"/api/v1/inspections/{insp_id}/photos",
        headers=ins_headers,
        files={"file": ("qc_photo.png", png_bytes, "image/png")},
    )
    assert photo.status_code == 201

    defects = client.get("/api/v1/inspections/defects", headers=adm_headers)
    assert defects.status_code == 200
