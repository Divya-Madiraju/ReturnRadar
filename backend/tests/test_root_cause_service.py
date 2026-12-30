"""Unit tests for Module 12 multi-factor root cause analysis engine."""

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.root_cause_service import compute_root_cause_analysis


def test_root_cause_analysis_correlates_all_eight_dimensions(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=45, num_orders=220, days_back=150)

    rca = compute_root_cause_analysis(db_session)
    assert rca["summary"]["total_returned_units_analyzed"] > 0
    assert rca["summary"]["dimensions_evaluated"] == 8

    dim_keys = {d["dimension"] for d in rca["root_cause_dimensions"]}
    assert dim_keys == {
        "product_quality",
        "sizing_and_fit",
        "description_accuracy",
        "packaging_quality",
        "delivery_performance",
        "supplier_performance",
        "category_concentration",
        "customer_feedback_sentiment",
    }

    for dim in rca["root_cause_dimensions"]:
        assert dim["explanation"]
        assert dim["recommended_action"]
        assert dim["severity"] in {"medium", "high", "critical"}

    # Sizing chart evidence should quantify missing vs present comparison
    sizing_dim = next(
        d for d in rca["root_cause_dimensions"] if d["dimension"] == "sizing_and_fit"
    )
    assert "return_rate_without_sizing_chart_pct" in sizing_dim["evidence"]

    assert len(rca["product_root_causes"]) >= 5
    assert len(rca["category_root_causes"]) >= 3
