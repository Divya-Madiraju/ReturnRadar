"""Tests verifying Module 6 financial separation between gross refunds, recovery, and net impact."""

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.financial_analytics import compute_financial_analytics


def test_financial_analytics_distinguishes_recovery_and_net_impact(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=180, days_back=120)
    res = compute_financial_analytics(db_session)
    s = res["summary"]

    assert s["total_returned_product_value"] > 0
    assert s["recoverable_inventory_value"] > 0
    assert s["return_shipping_expenses"] > 0
    assert s["reverse_logistics_costs"] > 0
    assert s["return_processing_costs"] > 0

    # Net economic impact must reflect recovery offset rather than equating all returns to 100% loss
    gross_plus_costs = (
        s["total_returned_product_value"]
        + s["replacement_costs"]
        + s["return_shipping_expenses"]
        + s["reverse_logistics_costs"]
        + s["return_processing_costs"]
    )
    assert s["net_economic_impact"] < gross_plus_costs
    assert len(res["category_breakdown"]) >= 3
    assert len(res["product_breakdown"]) >= 3
