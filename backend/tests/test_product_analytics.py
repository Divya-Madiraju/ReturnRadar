"""Tests for Module 3 product return analytics and SKU drilldown."""

import uuid

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.product_analytics import compute_product_analytics, get_product_drilldown


def test_product_analytics_leaderboards_and_drilldown(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=200, days_back=120)
    res = compute_product_analytics(db_session)

    assert len(res["products"]) > 0
    assert len(res["highest_return_products"]) > 0
    assert len(res["category_comparisons"]) >= 4
    assert len(res["brand_comparisons"]) >= 4

    # Highest list is sorted descending by return_rate_pct
    rates = [p["return_rate_pct"] for p in res["highest_return_products"]]
    assert rates == sorted(rates, reverse=True)

    top_id = uuid.UUID(res["highest_return_products"][0]["product_id"])
    drill = get_product_drilldown(db_session, top_id)
    assert drill["summary"]["sku"] == res["highest_return_products"][0]["sku"]
    assert len(drill["return_history"]) >= 1
