"""Recommendation engine REST endpoints for generation, filtering, and lifecycle tracking."""

import uuid
from collections import Counter
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import DomainNotFoundError
from app.core.rbac import require_permissions
from app.models.auth import User
from app.services.auth_service import record_audit_event
from app.services.recommendation_service import (
    generate_recommendations,
    list_recommendations,
    update_recommendation_status,
)

router = APIRouter(prefix="/recommendations", tags=["recommendations"])

RecommendationStatus = Literal["open", "in_progress", "implemented", "dismissed"]


class RecommendationUpdateRequest(BaseModel):
    status: RecommendationStatus
    assigned_to_user_id: uuid.UUID | None = None


@router.get("")
def read_recommendations(
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    rec_status: str | None = Query(default=None, alias="status"),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    all_items = list_recommendations(db)
    if not all_items:
        generate_recommendations(db)
        all_items = list_recommendations(db)

    filtered = [
        item
        for item in all_items
        if (category is None or item["category"] == category)
        and (priority is None or item["priority"] == priority)
        and (rec_status is None or item["status"] == rec_status)
    ]

    return {
        "total": len(filtered),
        "all_count": len(all_items),
        "priority_breakdown": dict(Counter(i["priority"] for i in all_items)),
        "status_breakdown": dict(Counter(i["status"] for i in all_items)),
        "category_breakdown": dict(Counter(i["category"] for i in all_items)),
        "items": filtered,
    }


@router.post("/generate")
def regenerate_recommendations(
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    summary = generate_recommendations(db)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="recommendations.generated",
        entity_type="recommendation",
        entity_id="batch",
        details=summary,
    )
    db.commit()
    return summary


@router.patch("/{recommendation_id}")
def patch_recommendation_status(
    recommendation_id: uuid.UUID,
    payload: RecommendationUpdateRequest,
    actor: User = Depends(require_permissions("risk:investigate")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        updated = update_recommendation_status(
            db,
            recommendation_id=recommendation_id,
            status=payload.status,
            assigned_to_user_id=payload.assigned_to_user_id or actor.id,
        )
    except DomainNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="recommendations.status_updated",
        entity_type="recommendation",
        entity_id=str(recommendation_id),
        details={"status": payload.status},
    )
    db.commit()
    return updated
