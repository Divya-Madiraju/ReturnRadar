"""Tests for daily, weekly, and monthly financial impact trend summaries."""

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.financial_analytics import compute_financial_timeseries


def test_financial_timeseries_daily_weekly_monthly(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=35, num_orders=150, days_back=90)

    monthly = compute_financial_timeseries(db_session, period="monthly")
    weekly = compute_financial_timeseries(db_session, period="weekly")
    daily = compute_financial_timeseries(db_session, period="daily")

    assert len(monthly) >= 2
    assert len(weekly) >= len(monthly)
    assert len(daily) >= len(weekly)
    for row in monthly:
        assert row["net_economic_impact"] >= 0.0
        assert "shipping_and_processing_cost" in row
