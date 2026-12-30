"""Tests for Module 11 offline TF-IDF + lexicon NLP sentiment and complaint classification."""

from sqlalchemy.orm import Session

from app.ml.sentiment_nlp import (
    analyze_sentiment_text,
    compute_feedback_and_review_analytics,
    ingest_customer_feedback,
    reclassify_stored_feedback,
)
from app.models.catalog import Product
from app.models.orders import Customer
from app.seeds.run_seed import run_full_synthetic_seed


def test_offline_sentiment_classification_and_aggregation(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=35, num_orders=160, days_back=120)

    neg = analyze_sentiment_text(
        "Item arrived cracked in the parcel because outer packaging lacked cushioning."
    )
    assert neg["sentiment_label"] == "negative"
    assert neg["sentiment_score"] < -0.18
    assert neg["complaint_category"] == "packaging_damage"

    pos = analyze_sentiment_text(
        "Works reliably, accurate sizing, and clean sturdy construction. Love it!", rating=5
    )
    assert pos["sentiment_label"] == "positive"
    assert pos["sentiment_score"] > 0.2

    cust = db_session.query(Customer).first()
    prod = db_session.query(Product).first()
    assert cust and prod

    created = ingest_customer_feedback(
        db_session,
        customer_id=cust.id,
        product_id=prod.id,
        feedback_text="Fit was noticeably tight across shoulders; sizing chart missing.",
    )
    assert created["sentiment_label"] == "negative"
    assert created["complaint_category"] == "sizing_fit"

    reclass = reclassify_stored_feedback(db_session)
    assert reclass["feedback_reclassified"] >= 1

    analytics = compute_feedback_and_review_analytics(db_session)
    assert analytics["summary"]["total_feedback"] >= 1
    assert analytics["summary"]["total_reviews"] >= 1
    assert len(analytics["complaint_breakdown"]) >= 1
    assert len(analytics["product_dissatisfaction"]) >= 1
