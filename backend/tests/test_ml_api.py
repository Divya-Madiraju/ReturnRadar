"""API integration tests for /api/v1/ml prediction, training, and benchmark endpoints."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import User
from app.models.catalog import Product
from app.seeds.run_seed import run_full_synthetic_seed


def test_ml_prediction_endpoints_and_rbac(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "artifacts_dir", tmp_path)
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=180, days_back=120)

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

    # Inspector cannot retrain ML models
    assert client.post("/api/v1/ml/train", headers=ins_headers).status_code == 403

    trained = client.post("/api/v1/ml/train", headers=an_headers)
    assert trained.status_code == 200
    assert len(trained.json()["benchmarks"]) == 4

    bench = client.get("/api/v1/ml/benchmark", headers=an_headers)
    assert bench.status_code == 200
    assert bench.json()["selected_model"] == trained.json()["selected_model"]

    prod = db_session.scalar(select(Product).where(Product.sku == "VT-ANC-11"))
    assert prod is not None

    pred = client.post(
        "/api/v1/ml/predict",
        headers=an_headers,
        json={
            "product_id": str(prod.id),
            "order_quantity": 2,
            "delivery_duration_days": 7,
            "shipping_carrier": "EcoFreight",
        },
    )
    assert pred.status_code == 200
    assert 0.0 <= pred.json()["predicted_probability"] <= 1.0
    assert len(pred.json()["contributing_factors"]) >= 1

    rankings = client.get("/api/v1/ml/predictions?limit_orders=8", headers=an_headers)
    assert rankings.status_code == 200
    assert len(rankings.json()["product_risk_rankings"]) == 30
    assert len(rankings.json()["order_risk_rankings"]) == 8
