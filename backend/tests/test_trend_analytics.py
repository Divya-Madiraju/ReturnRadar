"""Tests for Module 7 temporal, seasonal, and launch return trend analytics."""

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.trend_analytics import compute_trend_analytics


def test_trend_analytics_granularities_and_cohorts(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=180, days_back=120)

    monthly = compute_trend_analytics(db_session, granularity="monthly")
    weekly = compute_trend_analytics(db_session, granularity="weekly")
    daily = compute_trend_analytics(db_session, granularity="daily")

    assert len(monthly["series"]) >= 2
    assert len(weekly["series"]) >= len(monthly["series"])
    assert len(daily["series"]) >= len(weekly["series"])
    assert len(monthly["weekday_seasonality"]) == 7
    assert "rate_delta_pct" in monthly["period_comparison"]
