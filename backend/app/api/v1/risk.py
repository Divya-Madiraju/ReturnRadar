"""Fraud & abuse risk assessment scan and investigation workflow endpoints."""

import uuid
from collections import Counter
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import get_role_permissions, require_permissions
from app.ml.fraud_risk_engine import list_risk_assessments, run_fraud_risk_scan
from app.models.auth import User
from app.models.intelligence import RiskAssessment
from app.services.auth_service import record_audit_event

router = APIRouter(prefix="/risk-assessments", tags=["fraud_risk"])

InvestigationStatus = Literal["pending_review", "under_review", "resolved", "dismissed"]


class InvestigationUpdateRequest(BaseModel):
    investigation_status: InvestigationStatus
    assigned_investigator_id: uuid.UUID | None = None
    resolution_notes: str | None = Field(default=None, max_length=2000)


@router.get("")
def get_risk_assessments(
    subject_type: str | None = Query(default=None),
    risk_tier: str | None = Query(default=None),
    investigation_status: str | None = Query(default=None),
    actor: User = Depends(require_permissions("risk:investigate")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    role_name = actor.role.name if actor.role else ""
    perms = get_role_permissions(role_name, actor)
    all_items = list_risk_assessments(db, user_permissions=perms)

    tier_counts = Counter(item["risk_tier"] for item in all_items)
    status_counts = Counter(item["investigation_status"] for item in all_items)

    filtered = [
        item
        for item in all_items
        if (subject_type is None or item["subject_type"] == subject_type)
        and (risk_tier is None or item["risk_tier"] == risk_tier)
        and (
            investigation_status is None
            or item["investigation_status"] == investigation_status
        )
    ]

    return {
        "total": len(filtered),
        "all_count": len(all_items),
        "tier_breakdown": dict(tier_counts),
        "status_breakdown": dict(status_counts),
        "items": filtered,
    }


@router.post("/scan")
def trigger_fraud_risk_scan(
    actor: User = Depends(require_permissions("ml:run", "risk:investigate")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    summary = run_fraud_risk_scan(db)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="risk.scan_executed",
        entity_type="risk_assessment",
        entity_id="cohort_scan",
        details=summary,
    )
    db.commit()
    return summary


@router.patch("/{assessment_id}")
def update_investigation_record(
    assessment_id: uuid.UUID,
    payload: InvestigationUpdateRequest,
    actor: User = Depends(require_permissions("risk:investigate")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rec = db.scalar(select(RiskAssessment).where(RiskAssessment.id == assessment_id))
    if rec is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Risk assessment record not found",
        )

    rec.investigation_status = payload.investigation_status
    rec.assigned_investigator_id = payload.assigned_investigator_id or actor.id
    if payload.resolution_notes is not None:
        rec.resolution_notes = payload.resolution_notes

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="risk.investigation_updated",
        entity_type="risk_assessment",
        entity_id=str(rec.id),
        details={"investigation_status": rec.investigation_status},
    )
    db.commit()
    db.refresh(rec)
    return {
        "id": str(rec.id),
        "subject_type": rec.subject_type,
        "subject_id": rec.subject_id,
        "risk_score": float(rec.risk_score),
        "risk_tier": rec.risk_tier,
        "signals": rec.signals,
        "explanation": rec.explanation,
        "investigation_status": rec.investigation_status,
        "assigned_investigator_id": (
            str(rec.assigned_investigator_id) if rec.assigned_investigator_id else None
        ),
        "resolution_notes": rec.resolution_notes,
        "updated_at": rec.updated_at.isoformat(),
    }
