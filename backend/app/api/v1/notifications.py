"""Notification center, alert rule evaluation, and automation workflow endpoints."""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import DomainNotFoundError
from app.core.rbac import require_permissions
from app.models.auth import User
from app.models.intelligence import Notification
from app.services.auth_service import record_audit_event
from app.services.notification_service import (
    evaluate_alert_rules,
    list_notifications,
    list_workflow_executions,
    mark_notification_read,
    run_automation_workflow,
)
from app.services.scheduler_service import get_schedule_status, run_scheduled_cycle

router = APIRouter(prefix="/notifications", tags=["notifications"])

WorkflowName = Literal[
    "alert_rules_evaluation",
    "automated_return_summary",
    "risk_investigation_assignment",
    "supplier_quality_digest",
]


class WorkflowRunRequest(BaseModel):
    workflow_name: WorkflowName


@router.get("")
def get_notifications(
    unread_only: bool = Query(default=False),
    alert_type: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return list_notifications(
        db, unread_only=unread_only, alert_type=alert_type, severity=severity
    )


@router.post("/evaluate")
def trigger_alert_evaluation(
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    res = evaluate_alert_rules(db, trigger_type="manual")
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="notifications.evaluated",
        entity_type="notification",
        entity_id="rules_engine",
        details=res,
    )
    db.commit()
    return res


@router.patch("/{notification_id}/read")
def read_single_notification(
    notification_id: uuid.UUID,
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return mark_notification_read(db, notification_id=notification_id)
    except DomainNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/read-all")
def read_all_notifications(
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    now = datetime.now(UTC)
    rows = db.scalars(select(Notification).where(Notification.is_read.is_(False))).all()
    for n in rows:
        n.is_read = True
        n.read_at = now
    db.commit()
    return {"marked_read": len(rows)}


@router.get("/workflows")
def read_workflow_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    items = list_workflow_executions(db, limit=limit)
    return {"total": len(items), "items": items}


@router.post("/workflows/run")
def execute_workflow(
    payload: WorkflowRunRequest,
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    res = run_automation_workflow(
        db, workflow_name=payload.workflow_name, trigger_type="manual"
    )
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="automation.workflow_executed",
        entity_type="workflow_execution",
        entity_id=payload.workflow_name,
        details={"status": res["status"]},
    )
    db.commit()
    return res


@router.get("/workflows/schedule")
def read_workflow_schedule(
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_schedule_status(db)


@router.post("/workflows/run-scheduled-cycle")
def trigger_scheduled_cycle(
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cycle = run_scheduled_cycle(db, trigger_type="manual_cycle")
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="automation.scheduled_cycle_executed",
        entity_type="workflow_execution",
        entity_id="scheduled_cycle",
        details={
            "workflows_run": cycle["workflows_run"],
            "failed_count": cycle["failed_count"],
        },
    )
    db.commit()
    return cycle
