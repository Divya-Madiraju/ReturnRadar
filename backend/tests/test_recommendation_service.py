"""Tests for Section 7 evidence-backed recommendation engine (zero fabricated guarantees)."""

import uuid

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.recommendation_service import (
    generate_recommendations,
    list_recommendations,
    update_recommendation_status,
)


def test_recommendation_engine_generates_evidence_backed_actions(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=45, num_orders=230, days_back=150)

    res = generate_recommendations(db_session)
    assert res["recommendations_generated_or_updated"] >= 4

    recs = list_recommendations(db_session)
    assert len(recs) >= 4
    categories = {r["category"] for r in recs}
    assert len(categories.intersection({"sizing_fit", "supplier_audit", "batch_inspection"})) >= 2

    for r in recs:
        assert r["problem_title"]
        assert isinstance(r["evidence"], dict) and len(r["evidence"]) >= 1
        assert r["recommended_action"]
        assert r["potential_impact"]
        # Ensure we never fabricate guaranteed percentage reductions
        assert "guaranteed" not in r["potential_impact"].lower()
        assert r["priority"] in {"critical", "high", "medium", "low"}
        assert r["status"] == "open"

    # Re-running deduplicates while preserving status transitions
    first_id = recs[0]["id"]

    updated = update_recommendation_status(
        db_session, recommendation_id=uuid.UUID(first_id), status="in_progress"
    )
    assert updated["status"] == "in_progress"

    count_before = len(list_recommendations(db_session))
    generate_recommendations(db_session)
    after = list_recommendations(db_session)
    assert len(after) == count_before
    preserved = next(x for x in after if x["id"] == first_id)
    assert preserved["status"] == "in_progress"
