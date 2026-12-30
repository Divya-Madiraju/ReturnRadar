"""Phase 5 end-to-end integration tests: ML models, forecasting, anomalies, risk & charts."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ml.fraud_risk_engine import NON_PUNITIVE_NOTICE
from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_phase5_ml_pipeline_end_to_end(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "artifacts_dir", tmp_path)
    run_full_synthetic_seed(db_session, num_customers=55, num_orders=260, days_back=150)

    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Return probability model training & benchmark across 4 model families
    trained = client.post("/api/v1/ml/train", headers=headers)
    assert trained.status_code == 200
    t_json = trained.json()
    model_names = {b["model_name"] for b in t_json["benchmarks"]}
    assert model_names == {
        "logistic_regression",
        "random_forest",
        "gradient_boosting",
        "xgboost",
    }
    assert t_json["train_samples"] > t_json["validation_samples"]
    best = t_json["benchmarks"][0]
    assert best["roc_auc"] > 0.55
    assert 0.0 <= best["brier_score"] <= 0.5

    # 2. Scoring & confidence intervals
    scored = client.get("/api/v1/ml/predictions?limit_orders=12", headers=headers).json()
    assert len(scored["product_risk_rankings"]) == 30
    assert len(scored["order_risk_rankings"]) == 12
    for row in scored["order_risk_rankings"]:
        low, high = row["confidence_interval"]
        assert low <= row["predicted_probability"] <= high
        assert len(row["contributing_factors"]) >= 1

    # 3. Time-series forecasting across granularities + dashboard sync
    fc_run = client.post("/api/v1/forecasting/run?horizon=6", headers=headers)
    assert fc_run.status_code == 200
    assert fc_run.json()["status"] == "completed"
    assert fc_run.json()["summaries"]["weekly"]["predicted_horizon_total"] >= 0.0

    overview = client.get("/api/v1/dashboard/overview", headers=headers).json()
    assert overview["kpis"]["predicted_return_volume_30d"] >= 0.0
    assert len(overview["charts"]["actual_vs_predicted"]) >= 4

    # 4. Anomaly detection & non-punitive fraud risk workflows
    anom = client.post("/api/v1/anomalies/scan", headers=headers)
    assert anom.status_code == 200
    assert anom.json()["scanned_returns"] > 0

    risk_scan = client.post("/api/v1/risk-assessments/scan", headers=headers)
    assert risk_scan.status_code == 200
    risks = client.get("/api/v1/risk-assessments", headers=headers).json()
    for item in risks["items"]:
        if item["subject_type"] == "customer":
            assert NON_PUNITIVE_NOTICE in item["explanation"]
        assert item["investigation_status"] in {
            "pending_review",
            "under_review",
            "resolved",
            "dismissed",
        }

    # 5. Matplotlib diagnostic charts
    charts = client.post("/api/v1/ml/charts/generate", headers=headers)
    assert charts.status_code == 200
    assert len(charts.json()["charts"]) == 4
