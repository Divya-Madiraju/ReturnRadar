"""Tests for Matplotlib ML evaluation, ROC/calibration, and forecast residual chart exports."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ml.evaluation_charts import CHART_FILENAMES, generate_all_ml_evaluation_charts
from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_ml_evaluation_charts_generation_and_api(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "artifacts_dir", tmp_path)
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=190, days_back=120)

    summary = generate_all_ml_evaluation_charts(db_session, artifacts_dir=tmp_path)
    assert set(summary["charts"].keys()) == set(CHART_FILENAMES.keys())
    for key, info in summary["charts"].items():
        png_path = tmp_path / "charts" / info["filename"]
        assert png_path.exists()
        assert png_path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
        assert info["size_bytes"] > 5000, f"Chart {key} appears empty"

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

    assert client.post("/api/v1/ml/charts/generate", headers=ins_headers).status_code == 403

    gen_resp = client.post("/api/v1/ml/charts/generate", headers=an_headers)
    assert gen_resp.status_code == 200

    for chart_name in CHART_FILENAMES:
        img = client.get(f"/api/v1/ml/charts/{chart_name}", headers=an_headers)
        assert img.status_code == 200
        assert img.headers["content-type"] == "image/png"
        assert img.content[:8] == b"\x89PNG\r\n\x1a\n"

    assert client.get("/api/v1/ml/charts/invalid_chart", headers=an_headers).status_code == 422
