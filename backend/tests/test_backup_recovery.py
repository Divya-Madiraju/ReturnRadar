"""Tests for SHA-256 verified JSON database backup and recovery endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_backup_snapshot_create_list_verify_and_download(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=20, num_orders=75, days_back=60)

    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    analyst_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@returnradar.io", "password": "AnalystPass#2026"},
    ).json()["access_token"]

    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    analyst_headers = {"Authorization": f"Bearer {analyst_tok}"}

    assert client.get("/api/v1/admin/backup", headers=analyst_headers).status_code == 403

    created = client.post("/api/v1/admin/backup", headers=admin_headers)
    assert created.status_code == 201
    meta = created.json()
    assert meta["total_records"] > 0
    assert len(meta["sha256_checksum"]) == 64
    filename = meta["filename"]

    listing = client.get("/api/v1/admin/backup", headers=admin_headers)
    assert listing.status_code == 200
    assert any(item["filename"] == filename for item in listing.json()["items"])

    verified = client.post(
        "/api/v1/admin/backup/verify",
        headers=admin_headers,
        json={"filename": filename},
    )
    assert verified.status_code == 200
    assert verified.json()["valid"] is True
    assert verified.json()["counts_match"] is True

    downloaded = client.get(
        f"/api/v1/admin/backup/{filename}/download",
        headers=admin_headers,
    )
    assert downloaded.status_code == 200
    payload = downloaded.json()
    assert payload["metadata"]["sha256_checksum"] == meta["sha256_checksum"]

    # Mutate payload in memory and confirm integrity verifier detects tampering
    payload["tables"]["products"] = []
    tampered = client.post(
        "/api/v1/admin/backup/verify",
        headers=admin_headers,
        json={"snapshot": payload},
    )
    assert tampered.status_code == 200
    assert tampered.json()["valid"] is False

    # Guard path traversal attempts
    traversal = client.get(
        "/api/v1/admin/backup/..%2F..%2F.env/download", headers=admin_headers
    )
    assert traversal.status_code in (400, 404, 422)
