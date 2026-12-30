"""Module 8: Multi-model return probability training, validation benchmark, and persistence."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from app.core.config import get_settings
from app.ml.feature_engineering import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    build_order_item_feature_frame,
)

MODEL_ARTIFACT_FILENAME = "return_probability_bundle.joblib"
BENCHMARK_META_FILENAME = "return_probability_benchmark.json"


def _build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ]
    )


def _extract_feature_importance(pipeline: Pipeline) -> list[dict[str, Any]]:
    pre: ColumnTransformer = pipeline.named_steps["preprocessor"]
    clf = pipeline.named_steps["classifier"]
    names = list(pre.get_feature_names_out())

    if hasattr(clf, "feature_importances_"):
        raw_imp = np.asarray(clf.feature_importances_, dtype=float)
    elif hasattr(clf, "coef_"):
        raw_imp = np.abs(np.asarray(clf.coef_[0], dtype=float))
    else:
        raw_imp = np.ones(len(names), dtype=float)

    total = float(raw_imp.sum()) or 1.0
    normalized = raw_imp / total
    items = [
        {"feature": n.replace("num__", "").replace("cat__", ""), "importance": round(float(v), 4)}
        for n, v in zip(names, normalized, strict=False)
    ]
    items.sort(key=lambda x: x["importance"], reverse=True)
    return items[:12]


def _evaluate_binary_model(y_true: np.ndarray, probs: np.ndarray) -> dict[str, float]:
    preds = (probs >= 0.5).astype(int)
    has_both_classes = len(np.unique(y_true)) > 1
    return {
        "roc_auc": round(float(roc_auc_score(y_true, probs)) if has_both_classes else 0.5, 4),
        "pr_auc": round(
            float(average_precision_score(y_true, probs)) if has_both_classes else 0.5, 4
        ),
        "f1": round(float(f1_score(y_true, preds, zero_division=0)), 4),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "brier_score": round(float(brier_score_loss(y_true, probs)), 4),
    }


def train_and_benchmark_return_models(
    db: Session, *, artifacts_dir: Path | None = None
) -> dict[str, Any]:
    """Train Logistic Regression, Random Forest, Gradient Boosting, and XGBoost chronologically."""
    df = build_order_item_feature_frame(db)
    if len(df) < 30 or df["is_returned"].nunique() < 2:
        raise ValueError("Insufficient historical order and return samples to train ML models")

    df = df.sort_values("order_date").reset_index(drop=True)
    split_idx = max(20, int(len(df) * 0.8))
    if split_idx >= len(df) - 5:
        split_idx = len(df) - max(5, int(len(df) * 0.2))

    feature_cols = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    x_train, x_val = df.iloc[:split_idx][feature_cols], df.iloc[split_idx:][feature_cols]
    y_train = df.iloc[:split_idx]["is_returned"].to_numpy()
    y_val = df.iloc[split_idx:]["is_returned"].to_numpy()

    pos_rate = float(y_train.mean())
    scale_pos = max(1.0, (1.0 - pos_rate) / max(0.05, pos_rate))

    candidates: dict[str, Any] = {
        "logistic_regression": LogisticRegression(
            max_iter=1000, class_weight="balanced", random_state=42
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=160,
            max_depth=8,
            min_samples_leaf=3,
            class_weight="balanced_subsample",
            random_state=42,
        ),
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=140, learning_rate=0.06, max_depth=3, random_state=42
        ),
        "xgboost": XGBClassifier(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=scale_pos,
            eval_metric="logloss",
            random_state=42,
        ),
    }

    benchmark_rows: list[dict[str, Any]] = []
    trained_pipelines: dict[str, Pipeline] = {}

    for name, clf in candidates.items():
        pipe = Pipeline(
            steps=[("preprocessor", _build_preprocessor()), ("classifier", clf)]
        )
        pipe.fit(x_train, y_train)
        val_probs = pipe.predict_proba(x_val)[:, 1]
        metrics = _evaluate_binary_model(y_val, val_probs)
        benchmark_rows.append({"model_name": name, **metrics})
        trained_pipelines[name] = pipe

    benchmark_rows.sort(key=lambda r: (r["roc_auc"], -r["brier_score"]), reverse=True)
    winner_name = benchmark_rows[0]["model_name"]
    winner_pipe = trained_pipelines[winner_name]

    # Compute validation residual std for prediction uncertainty bounds
    val_probs_winner = winner_pipe.predict_proba(x_val)[:, 1]
    val_residuals = np.abs(y_val.astype(float) - val_probs_winner)
    uncertainty_halfwidth = round(float(np.percentile(val_residuals, 75) * 0.35), 4)

    feature_importance = _extract_feature_importance(winner_pipe)
    target_dir = artifacts_dir or get_settings().artifacts_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    metadata = {
        "selected_model": winner_name,
        "model_version": f"v1-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}",
        "trained_at": datetime.now(UTC).isoformat(),
        "train_samples": int(len(x_train)),
        "validation_samples": int(len(x_val)),
        "positive_rate_train": round(pos_rate, 4),
        "positive_rate_val": round(float(y_val.mean()), 4),
        "uncertainty_halfwidth": max(0.05, min(0.22, uncertainty_halfwidth)),
        "benchmarks": benchmark_rows,
        "feature_importance": feature_importance,
    }

    bundle = {
        "pipeline": winner_pipe,
        "metadata": metadata,
        "feature_cols": feature_cols,
        "feature_medians": {
            col: float(pd.to_numeric(df[col]).median()) for col in NUMERIC_FEATURES
        },
    }
    joblib.dump(bundle, target_dir / MODEL_ARTIFACT_FILENAME)
    (target_dir / BENCHMARK_META_FILENAME).write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata
