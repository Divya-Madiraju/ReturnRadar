"""Tests for ML return risk inference, explainability, confidence intervals, and persistence."""

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Product
from app.models.intelligence import MLPrediction
from app.seeds.run_seed import run_full_synthetic_seed
from app.services.ml_prediction_service import (
    get_model_benchmark,
    predict_return_risk,
    score_catalog_and_recent_orders,
)


def test_ml_inference_explainability_and_batch_scoring(
    db_session: Session, tmp_path: Path
) -> None:
    run_full_synthetic_seed(db_session, num_customers=45, num_orders=200, days_back=120)
    prod = db_session.scalar(select(Product).where(Product.sku == "VT-ANC-11"))
    assert prod is not None

    single = predict_return_risk(
        db_session,
        product_id=prod.id,
        order_quantity=1,
        delivery_duration_days=6,
        artifacts_dir=tmp_path,
    )
    assert 0.0 <= single["predicted_probability"] <= 1.0
    assert single["risk_category"] in {"low", "medium", "high"}
    low, high = single["confidence_interval"]
    assert 0.0 <= low <= single["predicted_probability"] <= high <= 1.0
    assert len(single["contributing_factors"]) >= 1

    bench = get_model_benchmark(db_session, artifacts_dir=tmp_path)
    assert len(bench["benchmarks"]) == 4

    batch = score_catalog_and_recent_orders(
        db_session, limit_orders=10, artifacts_dir=tmp_path
    )
    assert len(batch["product_risk_rankings"]) == 30
    assert len(batch["order_risk_rankings"]) == 10
    stored_count = db_session.scalar(select(func.count(MLPrediction.id))) or 0
    assert stored_count >= 40
