"""Tests verifying time-series return forecasting across granularities and scopes."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ml.forecasting_engine import generate_return_forecast
from app.models.catalog import ProductCategory
from app.models.intelligence import ForecastingResult
from app.seeds.run_seed import run_full_synthetic_seed


def test_forecasting_engine_granularities_and_category_scope(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=45, num_orders=200, days_back=150)

    weekly = generate_return_forecast(db_session, granularity="weekly", horizon=6)
    assert len(weekly["forecast"]) == 6
    assert weekly["metrics"]["mae"] >= 0.0
    assert weekly["metrics"]["rmse"] >= 0.0
    assert weekly["predicted_horizon_total"] >= 0.0
    for pt in weekly["forecast"]:
        assert pt["lower_bound"] <= pt["predicted_returns"] <= pt["upper_bound"]

    stored = db_session.scalar(select(func.count(ForecastingResult.id))) or 0
    assert stored == 6

    daily = generate_return_forecast(db_session, granularity="daily", horizon=14, persist=False)
    assert len(daily["forecast"]) == 14

    cat = db_session.scalar(select(ProductCategory))
    assert cat is not None
    cat_fc = generate_return_forecast(
        db_session,
        granularity="monthly",
        horizon=3,
        scope_type="category",
        scope_id=str(cat.id),
    )
    assert len(cat_fc["forecast"]) == 3
