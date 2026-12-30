"""Tests for return reason analytics service."""

from sqlalchemy.orm import Session

from app.schemas.analytics import AnalyticsFilterParams
from app.seeds.run_seed import run_full_synthetic_seed
from app.services.reason_analytics import compute_reason_analytics


def test_compute_reason_analytics_on_seeded_data(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=180, days_back=120)
    res = compute_reason_analytics(db_session)

    assert res["total_returned_units"] > 0
    assert 0.0 <= res["preventable_share_pct"] <= 100.0
    assert len(res["distribution"]) >= 3
    assert abs(sum(d["share_pct"] for d in res["distribution"]) - 100.0) < 0.5
    assert len(res["category_breakdown"]) >= 3
    assert len(res["monthly_trends"]) >= 2
    assert len(res["product_breakdown"]) >= 3

    # Filter by specific reason code narrows results consistently
    filtered = compute_reason_analytics(
        db_session, AnalyticsFilterParams(reason_code="wrong_size")
    )
    if filtered["total_returned_units"] > 0:
        assert len(filtered["distribution"]) == 1
        assert filtered["distribution"][0]["reason_code"] == "wrong_size"
