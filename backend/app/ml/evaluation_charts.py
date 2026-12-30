"""Matplotlib-based ML validation, calibration, feature importance, and forecast chart artifacts."""

from pathlib import Path
from typing import Any, Literal

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import roc_auc_score, roc_curve
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ml.feature_engineering import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    build_order_item_feature_frame,
)
from app.ml.forecasting_engine import generate_return_forecast
from app.services.ml_prediction_service import get_model_benchmark, load_or_train_bundle

ChartName = Literal[
    "model_comparison",
    "roc_and_calibration",
    "forecast_residuals",
    "feature_importance",
]

CHART_FILENAMES: dict[str, str] = {
    "model_comparison": "ml_model_comparison.png",
    "roc_and_calibration": "ml_roc_and_calibration.png",
    "forecast_residuals": "ml_forecast_residuals.png",
    "feature_importance": "ml_feature_importance.png",
}


def _charts_dir(artifacts_dir: Path | None = None) -> Path:
    base = artifacts_dir or get_settings().artifacts_dir
    out = base / "charts"
    out.mkdir(parents=True, exist_ok=True)
    return out


def generate_model_comparison_chart(
    benchmark: dict[str, Any], out_path: Path
) -> Path:
    rows = benchmark.get("benchmarks", [])
    models = [r["model_name"].replace("_", " ").title() for r in rows]
    roc = [r["roc_auc"] for r in rows]
    pr = [r["pr_auc"] for r in rows]
    f1 = [r["f1"] for r in rows]

    x = np.arange(len(models))
    width = 0.25

    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=130)
    ax.bar(x - width, roc, width, label="ROC-AUC", color="#1e3a8a")
    ax.bar(x, pr, width, label="PR-AUC", color="#0d9488")
    ax.bar(x + width, f1, width, label="F1 Score", color="#f59e0b")

    ax.set_ylabel("Score")
    ax.set_title(
        f"Return Probability Model Benchmark (Selected: {benchmark.get('selected_model')})"
    )
    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=12, ha="right")
    ax.set_ylim(0, 1.05)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_roc_and_calibration_chart(
    db: Session, bundle: dict[str, Any], out_path: Path
) -> Path:
    df = build_order_item_feature_frame(db).sort_values("order_date").reset_index(drop=True)
    split_idx = max(20, int(len(df) * 0.8))
    if split_idx >= len(df) - 5:
        split_idx = len(df) - max(5, int(len(df) * 0.2))

    feature_cols = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    x_val = df.iloc[split_idx:][feature_cols]
    y_val = df.iloc[split_idx:]["is_returned"].to_numpy()
    probs = bundle["pipeline"].predict_proba(x_val)[:, 1]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4), dpi=130)

    if len(np.unique(y_val)) > 1:
        fpr, tpr, _ = roc_curve(y_val, probs)
        auc_val = roc_auc_score(y_val, probs)
        ax1.plot(fpr, tpr, color="#1d4ed8", lw=2, label=f"ROC (AUC = {auc_val:.3f})")
    ax1.plot([0, 1], [0, 1], linestyle="--", color="#64748b", lw=1, label="Random Baseline")
    ax1.set_title("Validation ROC Curve")
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate")
    ax1.grid(alpha=0.3)
    ax1.legend(frameon=False, loc="lower right")

    n_bins = min(6, max(3, len(y_val) // 12))
    if len(np.unique(y_val)) > 1:
        prob_true, prob_pred = calibration_curve(
            y_val, probs, n_bins=n_bins, strategy="quantile"
        )
        ax2.plot(prob_pred, prob_true, "o-", color="#0f766e", lw=2, label="Model Calibration")
    ax2.plot([0, 1], [0, 1], linestyle="--", color="#64748b", lw=1, label="Perfect Calibration")
    ax2.set_title("Probability Calibration Curve")
    ax2.set_xlabel("Mean Predicted Probability")
    ax2.set_ylabel("Observed Return Fraction")
    ax2.grid(alpha=0.3)
    ax2.legend(frameon=False, loc="upper left")

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_feature_importance_chart(
    benchmark: dict[str, Any], out_path: Path
) -> Path:
    items = list(benchmark.get("feature_importance", []))[:10]
    items.reverse()
    labels = [it["feature"].replace("_", " ").title()[:32] for it in items]
    vals = [it["importance"] for it in items]

    fig, ax = plt.subplots(figsize=(8.8, 4.6), dpi=130)
    ax.barh(labels, vals, color="#2563eb")
    ax.set_xlabel("Normalized Relative Importance")
    ax.set_title("Top Drivers of Product Return Risk")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_forecast_residuals_chart(
    forecast_data: dict[str, Any], out_path: Path
) -> Path:
    series = forecast_data.get("actual_vs_predicted", [])
    hist = [p for p in series if not p["is_forecast"] and p["actual_returns"] is not None]
    fut = [p for p in series if p["is_forecast"]]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4), dpi=130)

    x_hist = np.arange(len(hist))
    act_y = [p["actual_returns"] for p in hist]
    fit_y = [p["predicted_returns"] for p in hist]
    ax1.plot(x_hist, act_y, "o-", color="#0f172a", label="Actual", ms=4)
    ax1.plot(x_hist, fit_y, "--", color="#2563eb", label="Fitted")
    if fut:
        x_fut = np.arange(len(hist), len(hist) + len(fut))
        fut_y = [p["predicted_returns"] for p in fut]
        low_y = [p["lower_bound"] for p in fut]
        high_y = [p["upper_bound"] for p in fut]
        ax1.plot(x_fut, fut_y, "o-", color="#d97706", label="Forecast", ms=4)
        ax1.fill_between(x_fut, low_y, high_y, color="#fbbf24", alpha=0.25)

    ax1.set_title(f"Return Volume Fit & Forecast ({forecast_data.get('model_name')})")
    ax1.set_xlabel("Time Period Index")
    ax1.set_ylabel("Returned Units")
    ax1.grid(alpha=0.3)
    ax1.legend(frameon=False)

    residuals = [a - f for a, f in zip(act_y, fit_y, strict=False)] or [0.0]
    ax2.hist(
        residuals,
        bins=min(10, max(4, len(residuals) // 2)),
        color="#0d9488",
        edgecolor="#fff",
    )
    ax2.axvline(0.0, color="#0f172a", linestyle="--", lw=1)
    smape_val = forecast_data["metrics"]["smape_pct"]
    ax2.set_title(f"In-Sample Residual Distribution (sMAPE: {smape_val}%)")
    ax2.set_xlabel("Actual - Fitted (Units)")
    ax2.set_ylabel("Frequency")
    ax2.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_all_ml_evaluation_charts(
    db: Session, *, artifacts_dir: Path | None = None
) -> dict[str, Any]:
    """Render all 4 Matplotlib evaluation artifacts and return paths."""
    out_dir = _charts_dir(artifacts_dir)
    bundle = load_or_train_bundle(db, artifacts_dir=artifacts_dir)
    benchmark = get_model_benchmark(db, artifacts_dir=artifacts_dir)
    forecast = generate_return_forecast(db, granularity="weekly", horizon=6, persist=False)

    paths = {
        "model_comparison": generate_model_comparison_chart(
            benchmark, out_dir / CHART_FILENAMES["model_comparison"]
        ),
        "roc_and_calibration": generate_roc_and_calibration_chart(
            db, bundle, out_dir / CHART_FILENAMES["roc_and_calibration"]
        ),
        "feature_importance": generate_feature_importance_chart(
            benchmark, out_dir / CHART_FILENAMES["feature_importance"]
        ),
        "forecast_residuals": generate_forecast_residuals_chart(
            forecast, out_dir / CHART_FILENAMES["forecast_residuals"]
        ),
    }
    return {
        "selected_model": benchmark.get("selected_model"),
        "forecast_model": forecast.get("model_name"),
        "charts": {
            key: {"filename": p.name, "size_bytes": p.stat().st_size}
            for key, p in paths.items()
        },
    }


def get_or_generate_chart_path(
    db: Session, chart_name: ChartName, *, artifacts_dir: Path | None = None
) -> Path:
    out_dir = _charts_dir(artifacts_dir)
    target = out_dir / CHART_FILENAMES[chart_name]
    if not target.exists():
        generate_all_ml_evaluation_charts(db, artifacts_dir=artifacts_dir)
    return target
