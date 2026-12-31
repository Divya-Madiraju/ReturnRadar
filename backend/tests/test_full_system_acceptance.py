"""Final Phase 9 acceptance suite verifying end-to-end platform integration and docs."""

from pathlib import Path

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.redis_client import cache_client
from app.main import app
from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_all_architecture_and_guide_docs_present() -> None:
    expected_docs = (
        "README.md",
        "docs/ARCHITECTURE.md",
        "docs/DATABASE.md",
        "docs/ML_METHODOLOGY.md",
        "docs/API_GUIDE.md",
        "docs/DEPLOYMENT.md",
    )
    for rel in expected_docs:
        doc = REPO_ROOT / rel
        assert doc.exists(), f"Missing documentation file: {rel}"
        assert len(doc.read_text(encoding="utf-8").strip()) > 300

    openapi_paths = app.openapi()["paths"]
    assert len(openapi_paths) >= 85


def test_enterprise_platform_lifecycle_acceptance(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "artifacts_dir", tmp_path)
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=160, days_back=120)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    assert login.status_code == 200
    assert login.headers["Cache-Control"] == "no-store"
    assert login.headers["X-Content-Type-Options"] == "nosniff"
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    fake_redis = fakeredis.FakeRedis(decode_responses=True)
    cache_client.set_client(fake_redis)
    try:
        ov1 = client.get("/api/v1/dashboard/overview", headers=headers)
        assert ov1.status_code == 200
        assert ov1.headers["X-Cache"] == "MISS"

        ov2 = client.get("/api/v1/dashboard/overview", headers=headers)
        assert ov2.status_code == 200
        assert ov2.headers["X-Cache"] == "HIT"

        rca = client.get("/api/v1/root-causes", headers=headers)
        assert rca.status_code == 200
        assert rca.json()["summary"]["dimensions_evaluated"] == 8

        recs = client.post("/api/v1/recommendations/generate", headers=headers)
        assert recs.status_code == 200
        assert recs.json()["recommendations_generated_or_updated"] >= 1

        cycle = client.post(
            "/api/v1/notifications/workflows/run-scheduled-cycle", headers=headers
        )
        assert cycle.status_code == 200
        assert cycle.json()["workflows_run"] == 4
        assert cycle.json()["failed_count"] == 0

        # Scheduled cycle invalidates dashboard cache automatically
        ov3 = client.get("/api/v1/dashboard/overview", headers=headers)
        assert ov3.status_code == 200
        assert ov3.headers["X-Cache"] == "MISS"

        pdf = client.get(
            "/api/v1/reports/export?report_type=executive_summary&format=pdf",
            headers=headers,
        )
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF")

        snap = client.post("/api/v1/admin/backup", headers=headers)
        assert snap.status_code == 201
        filename = snap.json()["filename"]

        verified = client.post(
            "/api/v1/admin/backup/verify",
            headers=headers,
            json={"filename": filename},
        )
        assert verified.status_code == 200
        assert verified.json()["valid"] is True

        audit = client.get("/api/v1/admin/audit-logs?limit=50", headers=headers)
        assert audit.status_code == 200
        actions = {row["action"] for row in audit.json()["items"]}
        assert "admin.backup_created" in actions
        assert "automation.scheduled_cycle_executed" in actions
    finally:
        cache_client.set_client(None)
