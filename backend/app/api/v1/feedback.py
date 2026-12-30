"""Customer feedback ingestion, NLP sentiment classification, and review analytics endpoints."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.ml.sentiment_nlp import (
    analyze_sentiment_text,
    compute_feedback_and_review_analytics,
    ingest_customer_feedback,
    reclassify_stored_feedback,
)
from app.models.auth import User
from app.models.catalog import Product
from app.models.orders import Customer
from app.services.auth_service import record_audit_event

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackCreateRequest(BaseModel):
    customer_id: uuid.UUID
    product_id: uuid.UUID
    return_request_id: uuid.UUID | None = None
    feedback_text: str = Field(..., min_length=5, max_length=2000)
    channel: str = Field(default="return_portal", max_length=32)


class SentimentPreviewRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=2000)
    rating: int | None = Field(default=None, ge=1, le=5)


@router.get("")
def read_feedback_analytics(
    product_id: uuid.UUID | None = Query(default=None),
    sentiment_label: str | None = Query(default=None),
    complaint_category: str | None = Query(default=None),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_feedback_and_review_analytics(
        db,
        product_id=product_id,
        sentiment_label=sentiment_label,
        complaint_category=complaint_category,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_customer_feedback(
    payload: FeedbackCreateRequest,
    actor: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if db.get(Customer, payload.customer_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
    if db.get(Product, payload.product_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    created = ingest_customer_feedback(
        db,
        customer_id=payload.customer_id,
        product_id=payload.product_id,
        return_request_id=payload.return_request_id,
        feedback_text=payload.feedback_text,
        channel=payload.channel,
    )
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="feedback.submitted",
        entity_type="customer_feedback",
        entity_id=created["id"],
        details={
            "sentiment_label": created["sentiment_label"],
            "complaint_category": created["complaint_category"],
        },
    )
    db.commit()
    return created


@router.post("/score")
def preview_sentiment_classification(
    payload: SentimentPreviewRequest,
    _: User = Depends(require_permissions("analytics:read")),
) -> dict[str, Any]:
    return analyze_sentiment_text(payload.text, rating=payload.rating)


@router.post("/reclassify")
def batch_reclassify_feedback(
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    summary = reclassify_stored_feedback(db)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="feedback.nlp_reclassified",
        entity_type="customer_feedback",
        entity_id="batch",
        details=summary,
    )
    db.commit()
    return summary
