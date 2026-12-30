"""Tests for Module 5 supplier quality scorecards and batch defect analytics."""

import uuid

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.supplier_analytics import compute_supplier_analytics, get_supplier_detail


def test_supplier_analytics_scorecard_and_batches(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=200, days_back=120)
    res = compute_supplier_analytics(db_session)

    assert len(res["suppliers"]) == 6
    assert len(res["batch_analysis"]) >= 3
    scores = [s["performance_score"] for s in res["suppliers"]]
    assert scores == sorted(scores)
    assert all(0.0 <= sc <= 100.0 for sc in scores)

    sid = uuid.UUID(res["suppliers"][0]["supplier_id"])
    detail = get_supplier_detail(db_session, sid)
    assert detail["supplier"]["supplier_id"] == str(sid)
