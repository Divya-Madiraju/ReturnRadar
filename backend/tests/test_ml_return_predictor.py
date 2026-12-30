"""Tests verifying multi-model return probability training, benchmark, and artifact persistence."""

from pathlib import Path

from sqlalchemy.orm import Session

from app.ml.return_predictor import (
    BENCHMARK_META_FILENAME,
    MODEL_ARTIFACT_FILENAME,
    train_and_benchmark_return_models,
)
from app.seeds.run_seed import run_full_synthetic_seed


def test_train_and_benchmark_all_4_models(db_session: Session, tmp_path: Path) -> None:
    run_full_synthetic_seed(db_session, num_customers=50, num_orders=220, days_back=150)

    meta = train_and_benchmark_return_models(db_session, artifacts_dir=tmp_path)
    assert meta["train_samples"] >= 150
    assert meta["validation_samples"] >= 30
    assert len(meta["benchmarks"]) == 4

    model_names = {b["model_name"] for b in meta["benchmarks"]}
    assert model_names == {
        "logistic_regression",
        "random_forest",
        "gradient_boosting",
        "xgboost",
    }
    assert meta["selected_model"] == meta["benchmarks"][0]["model_name"]
    assert all(0.0 <= b["roc_auc"] <= 1.0 for b in meta["benchmarks"])
    assert len(meta["feature_importance"]) >= 5
    assert (tmp_path / MODEL_ARTIFACT_FILENAME).exists()
    assert (tmp_path / BENCHMARK_META_FILENAME).exists()
