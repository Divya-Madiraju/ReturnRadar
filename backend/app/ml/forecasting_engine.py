"""Module 9: Time-series return volume forecasting (Holt-Winters & Seasonal Ridge)."""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.models.catalog import Product
from app.models.intelligence import ForecastingResult
from app.models.returns import ReturnItem, ReturnRequest


def _load_daily_return_series(
    db: Session,
    *,
    scope_type: str = "global",
    scope_id: str = "all",
) -> pd.Series:
    stmt = (
        select(ReturnRequest.requested_at, ReturnItem.quantity)
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Product, ReturnItem.product_id == Product.id)
    )
    if scope_type == "category" and scope_id != "all":
        stmt = stmt.where(Product.category_id == uuid.UUID(scope_id))
    elif scope_type == "product" and scope_id != "all":
        stmt = stmt.where(ReturnItem.product_id == uuid.UUID(scope_id))

    rows = db.execute(stmt).all()
    if not rows:
        today = datetime.now(UTC).date()
        idx = pd.date_range(end=today, periods=30, freq="D")
        return pd.Series(np.zeros(len(idx)), index=idx)

    dates: list[date] = []
    qtys: list[float] = []
    for r in rows:
        dt = r.requested_at if r.requested_at.tzinfo else r.requested_at.replace(tzinfo=UTC)
        dates.append(dt.date())
        qtys.append(float(r.quantity))

    frame = pd.DataFrame({"ds": pd.to_datetime(dates), "y": qtys})
    daily = frame.groupby("ds")["y"].sum().sort_index()
    full_idx = pd.date_range(start=daily.index.min(), end=daily.index.max(), freq="D")
    return daily.reindex(full_idx, fill_value=0.0)


def _resample_series(daily: pd.Series, granularity: str) -> pd.Series:
    if granularity == "weekly":
        return daily.resample("W-MON").sum()
    if granularity == "monthly":
        return daily.resample("MS").sum()
    return daily


def _seasonal_ridge_forecast(
    values: np.ndarray, horizon: int, period_len: int
) -> tuple[np.ndarray, np.ndarray, str]:
    n = len(values)
    t = np.arange(n, dtype=float)
    x_train = np.column_stack(
        [
            t,
            np.sin(2 * np.pi * t / max(2, period_len)),
            np.cos(2 * np.pi * t / max(2, period_len)),
        ]
    )
    model = Ridge(alpha=1.5)
    model.fit(x_train, values)
    fitted = np.maximum(0.0, model.predict(x_train))

    t_fut = np.arange(n, n + horizon, dtype=float)
    x_fut = np.column_stack(
        [
            t_fut,
            np.sin(2 * np.pi * t_fut / max(2, period_len)),
            np.cos(2 * np.pi * t_fut / max(2, period_len)),
        ]
    )
    preds = np.maximum(0.0, model.predict(x_fut))
    return fitted, preds, "SeasonalRidge"


def _fit_forecast(
    values: np.ndarray, horizon: int, granularity: str
) -> tuple[np.ndarray, np.ndarray, str]:
    season_len = 7 if granularity == "daily" else (4 if granularity == "weekly" else 12)
    if len(values) >= max(16, season_len * 2) and np.sum(values) > 0:
        try:
            hw = ExponentialSmoothing(
                values,
                trend="add",
                damped_trend=True,
                seasonal="add",
                seasonal_periods=season_len,
            ).fit(optimized=True)
            fitted = np.maximum(0.0, np.asarray(hw.fittedvalues, dtype=float))
            preds = np.maximum(0.0, np.asarray(hw.forecast(horizon), dtype=float))
            return fitted, preds, "HoltWintersSeasonal"
        except Exception:
            pass

    return _seasonal_ridge_forecast(values, horizon, season_len)


def generate_return_forecast(
    db: Session,
    *,
    granularity: str = "weekly",
    horizon: int = 8,
    scope_type: str = "global",
    scope_id: str = "all",
    persist: bool = True,
) -> dict[str, Any]:
    """Forecast return volumes, evaluate backtest accuracy, and persist results."""
    daily = _load_daily_return_series(db, scope_type=scope_type, scope_id=scope_id)
    series = _resample_series(daily, granularity)
    values = series.to_numpy(dtype=float)

    if len(values) < 4:
        values = np.pad(values, (4 - len(values), 0), mode="edge")
        idx = pd.date_range(end=series.index.max(), periods=len(values), freq="D")
        series = pd.Series(values, index=idx)

    holdout = min(max(2, len(values) // 5), 6)
    train_vals = values[:-holdout]
    test_vals = values[-holdout:]
    _, holdout_preds, _ = _fit_forecast(train_vals, holdout, granularity)

    mae = float(np.mean(np.abs(test_vals - holdout_preds)))
    rmse = float(np.sqrt(np.mean((test_vals - holdout_preds) ** 2)))
    denom = np.maximum(1.0, (np.abs(test_vals) + np.abs(holdout_preds)) / 2.0)
    smape = float(np.mean(np.abs(test_vals - holdout_preds) / denom) * 100.0)

    fitted, forecast_vals, model_name = _fit_forecast(values, horizon, granularity)
    resid_std = float(np.std(values - fitted)) if len(values) > 2 else max(1.0, mae)
    band = max(1.0, 1.64 * resid_std)

    last_dt = series.index[-1].date()
    step_days = 1 if granularity == "daily" else (7 if granularity == "weekly" else 30)

    actual_vs_predicted: list[dict[str, Any]] = []
    hist_start = max(0, len(series) - 24)
    for dt_idx, act, fit in zip(
        series.index[hist_start:],
        values[hist_start:],
        fitted[hist_start:],
        strict=False,
    ):
        actual_vs_predicted.append(
            {
                "date": dt_idx.date().isoformat(),
                "actual_returns": round(float(act), 2),
                "predicted_returns": round(float(fit), 2),
                "lower_bound": round(max(0.0, float(fit) - band), 2),
                "upper_bound": round(float(fit) + band, 2),
                "is_forecast": False,
            }
        )

    forecast_points: list[dict[str, Any]] = []
    if persist:
        db.execute(
            delete(ForecastingResult).where(
                ForecastingResult.granularity == granularity,
                ForecastingResult.scope_type == scope_type,
                ForecastingResult.scope_id == scope_id,
            )
        )

    for step in range(1, horizon + 1):
        f_date = last_dt + timedelta(days=step * step_days)
        pred_val = round(float(forecast_vals[step - 1]), 2)
        low_val = round(max(0.0, pred_val - band), 2)
        high_val = round(pred_val + band, 2)
        point = {
            "date": f_date.isoformat(),
            "actual_returns": None,
            "predicted_returns": pred_val,
            "lower_bound": low_val,
            "upper_bound": high_val,
            "is_forecast": True,
        }
        forecast_points.append(point)
        if persist:
            db.add(
                ForecastingResult(
                    granularity=granularity,
                    scope_type=scope_type,
                    scope_id=scope_id,
                    forecast_date=f_date,
                    predicted_returns=Decimal(f"{pred_val:.2f}"),
                    lower_bound=Decimal(f"{low_val:.2f}"),
                    upper_bound=Decimal(f"{high_val:.2f}"),
                    model_name=model_name,
                    mape_score=Decimal(f"{smape:.4f}"),
                )
            )

    if persist:
        db.commit()

    return {
        "granularity": granularity,
        "scope_type": scope_type,
        "scope_id": scope_id,
        "model_name": model_name,
        "metrics": {
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "smape_pct": round(smape, 2),
        },
        "actual_vs_predicted": actual_vs_predicted + forecast_points,
        "forecast": forecast_points,
        "predicted_horizon_total": round(sum(p["predicted_returns"] for p in forecast_points), 1),
    }
