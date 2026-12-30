"""Anomaly detection scan, listing, filtering, and investigation status endpoints."""

import uuid
from collections import Counter
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.ml.anomaly_detector import list_anomalies, run_anomaly_detection_scan
from app.models.auth import User
from app.models.intelligence import AnomalyRecord
from app.services.auth_service import record_audit_event

router = APIRouter(prefix="/anomalies", tags=["anomalies"])

AnomalyStatus = Literal["open", "acknowledged", "investigating", "resolved", "dismissed"]


class AnomalyStatusUpdateRequest(BaseModel):
    status: AnomalyStatus
    notes: str | None = Field(default=None, max_length=1000)


@router.get("")
def get_anomalies(
    anomaly_status: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    anomaly_type: str | None = Query(default=None),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    all_items = list_anomalies(db, status=None)
    sev_counts = Counter(item["severity"] for item in all_items)
    type_counts = Counter(item["anomaly_type"] for item in all_items)
    open_count = sum(1 for item in all_items if item["status"] == "open")

    filtered = [
        item
        for item in all_items
        if (anomaly_status is None or item["status"] == anomaly_status)
        and (severity is None or item["severity"] == severity)
        and (anomaly_type is None or item["anomaly_type"] == anomaly_type)
    ]

    return {
        "total": len(filtered),
        "all_count": len(all_items),
        "open_count": open_count,
        "severity_breakdown": dict(sev_counts),
        "type_breakdown": dict(type_counts),
        "items": filtered,
    }


@router.post("/scan")
def trigger_anomaly_scan(
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    summary = run_anomaly_detection_scan(db)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="ml.anomaly_scan",
        entity_type="anomaly_record",
        entity_id="batch_scan",
        details=summary,
    )
    db.commit()
    return summary


@router.patch("/{anomaly_id}/status")
def update_anomaly_status(
    anomaly_id: uuid.UUID,
    payload: AnomalyStatusUpdateRequest,
    actor: User = Depends(require_permissions("risk:investigate")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rec = db.scalar(select(AnomalyRecord).where(AnomalyRecord.id == anomaly_id))
    if rec is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Anomaly record not found",
        )

    rec.status = payload.status
    if payload.status != "open":
        rec.acknowledged_by_user_id = actor.id
    if payload.notes:
        details = dict(rec.details or {})
        details["analyst_notes"] = payload.notes
        rec.details = details

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="anomaly.status_updated",
        entity_type="anomaly_record",
        entity_id=str(rec.id),
        details={"status": payload.status, "has_notes": bool(payload.notes)},
    )
    db.commit()
    db.refresh(rec)
    return {
        "id": str(rec.id),
        "anomaly_type": rec.anomaly_type,
        "entity_type": rec.entity_type,
        "entity_id": rec.entity_id,
        "severity": rec.severity,
        "anomaly_score": float(rec.anomaly_score),
        "expected_value": float(rec.expected_value) if rec.expected_value is not None else None,
        "observed_value": float(rec.observed_value) if rec.observed_value is not None else None,
        "explanation": rec.explanation,
        "details": rec.details,
        "status": rec.status,
        "acknowledged_by_user_id": (
            str(rec.acknowledged_by_user_id) if rec.acknowledged_by_user_id else None
        ),
        "detected_at": rec.detected_at.isoformat(),
    }
