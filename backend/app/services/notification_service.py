"""Section 12: Automated return alert rules, workflow executions, and notification history."""

import uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import DomainNotFoundError
from app.models.auth import Role, User
from app.models.catalog import Product
from app.models.intelligence import (
    AnomalyRecord,
    Notification,
    RiskAssessment,
    WorkflowExecution,
)
from app.models.operations import ProductDefect
from app.models.returns import Refund, ReturnRequest
from app.services.financial_analytics import compute_financial_analytics
from app.services.product_analytics import compute_product_analytics
from app.services.supplier_analytics import compute_supplier_analytics


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _create_notification_if_new(
    db: Session,
    *,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    recipient_user_id: uuid.UUID | None = None,
) -> Notification | None:
    existing = db.scalar(
        select(Notification).where(
            Notification.alert_type == alert_type,
            Notification.entity_type == entity_type,
            Notification.entity_id == entity_id,
            Notification.is_read.is_(False),
        )
    )
    if existing is not None:
        existing.severity = severity
        existing.title = title
        existing.message = message
        return None

    notif = Notification(
        recipient_user_id=recipient_user_id,
        alert_type=alert_type,
        severity=severity,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        is_read=False,
    )
    db.add(notif)
    return notif


def evaluate_alert_rules(db: Session, *, trigger_type: str = "manual") -> dict[str, Any]:
    """Evaluate all 9 operational, financial, quality, and ML alert rules."""
    started = datetime.now(UTC)
    settings = get_settings()
    rate_limit_pct = settings.high_return_rate_threshold * 100.0
    created_count = 0
    rule_hits: Counter[str] = Counter()

    def _emit(
        *,
        alert_type: str,
        severity: str,
        title: str,
        message: str,
        entity_type: str | None = None,
        entity_id: str | None = None,
        recipient_user_id: uuid.UUID | None = None,
    ) -> None:
        nonlocal created_count
        rule_hits[alert_type] += 1
        res = _create_notification_if_new(
            db,
            alert_type=alert_type,
            severity=severity,
            title=title,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
            recipient_user_id=recipient_user_id,
        )
        if res is not None:
            created_count += 1

    # 1. High product return rate
    prod_data = compute_product_analytics(db)
    for p in prod_data["highest_return_products"][:10]:
        if p["return_rate_pct"] >= rate_limit_pct and p["returned_units"] >= 3:
            _emit(
                alert_type="high_product_return_rate",
                severity="high" if p["return_rate_pct"] >= 25.0 else "warning",
                title=f"High return rate on {p['sku']} ({p['return_rate_pct']}%)",
                message=(
                    f"{p['name']} reached {p['return_rate_pct']}% return rate "
                    f"({p['returned_units']} units returned)."
                ),
                entity_type="product",
                entity_id=p["product_id"],
            )

    # 2 & 6. Sudden return spikes + abnormal return patterns
    open_anoms = db.scalars(
        select(AnomalyRecord).where(AnomalyRecord.status == "open")
    ).all()
    for a in open_anoms:
        if a.anomaly_type == "daily_return_spike":
            _emit(
                alert_type="sudden_return_spike",
                severity="critical" if a.severity == "critical" else "high",
                title=f"Sudden return spike detected ({a.entity_id})",
                message=a.explanation,
                entity_type="anomaly_record",
                entity_id=str(a.id),
            )
        else:
            _emit(
                alert_type="abnormal_return_pattern",
                severity=a.severity,
                title=f"Abnormal return pattern: {a.anomaly_type.replace('_', ' ')}",
                message=a.explanation,
                entity_type="anomaly_record",
                entity_id=str(a.id),
            )

    # 3. High refund expenditure
    fin = compute_financial_analytics(db)
    refund_spend = fin["summary"]["refund_expenditure"]
    net_impact = fin["summary"]["net_economic_impact"]
    if refund_spend >= 2000.0 or net_impact >= 2000.0:
        _emit(
            alert_type="high_refund_expenditure",
            severity="high" if refund_spend >= 5000.0 else "warning",
            title=f"Elevated refund expenditure (${refund_spend:,.2f})",
            message=(
                f"Cumulative refunds total ${refund_spend:,.2f} with net economic impact "
                f"of ${net_impact:,.2f} after recovery."
            ),
            entity_type="finance_summary",
            entity_id="global",
        )

    # 4. Supplier quality problems
    sup_data = compute_supplier_analytics(db)
    for s in sup_data["flagged_suppliers"]:
        _emit(
            alert_type="supplier_quality_problem",
            severity="critical" if s["status_tier"] == "critical_review" else "high",
            title=f"Supplier quality alert: {s['name']} ({s['return_rate_pct']}% returns)",
            message=s["recommendation"],
            entity_type="supplier",
            entity_id=s["supplier_id"],
        )

    # 5. Repeated product defects
    defect_counts: dict[uuid.UUID, int] = defaultdict(int)
    for d in db.scalars(select(ProductDefect)).all():
        defect_counts[d.product_id] += 1
    prods_by_id = {p.id: p for p in db.scalars(select(Product)).all()}
    for pid, cnt in defect_counts.items():
        if cnt >= 3 and pid in prods_by_id:
            prod = prods_by_id[pid]
            _emit(
                alert_type="repeated_product_defects",
                severity="high",
                title=f"Repeated defects on {prod.sku} ({cnt} QC logs)",
                message=(
                    f"{prod.name} has {cnt} logged quality defects across batch "
                    f"{prod.batch_code or 'N/A'}."
                ),
                entity_type="product",
                entity_id=str(pid),
            )

    # 7. Pending inspections & 8. Delayed refunds & 9. Return processing delays
    now = datetime.now(UTC)
    pending_insp_cnt = 0
    delayed_processing_ids: list[str] = []
    for req in db.scalars(select(ReturnRequest)).all():
        if req.status in {"Received", "Inspection Pending"}:
            pending_insp_cnt += 1
        if req.status not in {"Completed", "Rejected"}:
            age_hours = (now - _utc(req.requested_at)).total_seconds() / 3600.0
            if age_hours >= 72.0:
                delayed_processing_ids.append(req.return_number)

    if pending_insp_cnt > 0:
        _emit(
            alert_type="pending_inspections",
            severity="warning" if pending_insp_cnt < 10 else "high",
            title=f"{pending_insp_cnt} return(s) awaiting QC inspection",
            message=(
                f"{pending_insp_cnt} received item(s) require inspection disposition to unlock "
                "inventory recovery and settlement."
            ),
            entity_type="inspection_queue",
            entity_id="global",
        )

    pending_refunds = db.scalars(
        select(Refund).where(Refund.status.in_(["pending", "processing"]))
    ).all()
    if pending_refunds:
        total_pending = sum(float(rf.amount) for rf in pending_refunds)
        _emit(
            alert_type="delayed_refunds",
            severity="high" if len(pending_refunds) >= 5 else "warning",
            title=f"{len(pending_refunds)} refund(s) pending disbursement (${total_pending:,.2f})",
            message=(
                f"${total_pending:,.2f} across {len(pending_refunds)} approved return(s) remains "
                "pending settlement completion."
            ),
            entity_type="refund_queue",
            entity_id="global",
        )

    if delayed_processing_ids:
        _emit(
            alert_type="return_processing_delays",
            severity="high" if len(delayed_processing_ids) >= 5 else "warning",
            title=f"{len(delayed_processing_ids)} return(s) open beyond 72h SLA",
            message=(
                "Sample delayed RMA(s): "
                + ", ".join(delayed_processing_ids[:5])
                + ("..." if len(delayed_processing_ids) > 5 else "")
            ),
            entity_type="return_sla",
            entity_id="global",
        )

    completed = datetime.now(UTC)
    db.add(
        WorkflowExecution(
            workflow_name="alert_rules_evaluation",
            trigger_type=trigger_type,
            status="completed",
            started_at=started,
            completed_at=completed,
            items_processed=sum(rule_hits.values()),
            summary={"new_notifications": created_count, "rule_hits": dict(rule_hits)},
        )
    )
    db.commit()
    return {
        "new_notifications": created_count,
        "total_conditions_matched": sum(rule_hits.values()),
        "rule_breakdown": dict(rule_hits),
    }


def run_automation_workflow(
    db: Session,
    *,
    workflow_name: str,
    trigger_type: str = "manual",
) -> dict[str, Any]:
    """Execute scheduled/on-demand operational automation and log WorkflowExecution."""
    started = datetime.now(UTC)

    if workflow_name == "alert_rules_evaluation":
        res = evaluate_alert_rules(db, trigger_type=trigger_type)
        return {"workflow_name": workflow_name, "status": "completed", "result": res}

    items_processed = 0
    summary: dict[str, Any] = {}

    if workflow_name == "automated_return_summary":
        fin = compute_financial_analytics(db)
        items_processed = db.query(ReturnRequest).count()
        msg = (
            f"Summary: {items_processed} return request(s), "
            f"${fin['summary']['refund_expenditure']:,.2f} refunds, "
            f"${fin['summary']['recoverable_inventory_value']:,.2f} recovered, "
            f"${fin['summary']['net_economic_impact']:,.2f} net economic impact."
        )
        _create_notification_if_new(
            db,
            alert_type="automated_return_summary",
            severity="info",
            title=f"Automated Return Summary ({datetime.now(UTC).date().isoformat()})",
            message=msg,
            entity_type="workflow_report",
            entity_id=datetime.now(UTC).date().isoformat(),
        )
        summary = fin["summary"]

    elif workflow_name == "risk_investigation_assignment":
        investigator = db.scalar(
            select(User)
            .join(Role, User.role_id == Role.id)
            .where(
                Role.name.in_(["risk_investigator", "analyst", "admin"]),
                User.is_active.is_(True),
            )
        )
        unassigned = db.scalars(
            select(RiskAssessment).where(
                RiskAssessment.investigation_status == "pending_review",
                RiskAssessment.assigned_investigator_id.is_(None),
            )
        ).all()
        for ra in unassigned:
            if investigator is not None:
                ra.assigned_investigator_id = investigator.id
            ra.investigation_status = "under_review"
            _create_notification_if_new(
                db,
                alert_type="return_risk_assignment",
                severity="high" if ra.risk_tier == "high" else "warning",
                title=f"Investigation assigned: {ra.subject_type} risk {ra.risk_score}/100",
                message=ra.explanation,
                entity_type="risk_assessment",
                entity_id=str(ra.id),
                recipient_user_id=investigator.id if investigator else None,
            )
            items_processed += 1
        summary = {
            "assigned_cases": items_processed,
            "investigator": investigator.email if investigator else None,
        }

    elif workflow_name == "supplier_quality_digest":
        sup_data = compute_supplier_analytics(db)
        flagged = sup_data["flagged_suppliers"]
        items_processed = len(flagged)
        if flagged:
            names = ", ".join(s["name"] for s in flagged[:4])
            _create_notification_if_new(
                db,
                alert_type="supplier_quality_digest",
                severity="warning",
                title=f"Supplier Quality Digest: {items_processed} vendor(s) flagged",
                message=f"Vendors requiring CAPA/QC review: {names}.",
                entity_type="supplier_digest",
                entity_id=datetime.now(UTC).date().isoformat(),
            )
        summary = {"flagged_suppliers": items_processed}

    else:
        raise ValueError(f"Unsupported automation workflow: {workflow_name}")

    completed = datetime.now(UTC)
    wf = WorkflowExecution(
        workflow_name=workflow_name,
        trigger_type=trigger_type,
        status="completed",
        started_at=started,
        completed_at=completed,
        items_processed=items_processed,
        summary=summary,
    )
    db.add(wf)
    db.commit()
    return {
        "workflow_id": str(wf.id),
        "workflow_name": workflow_name,
        "status": "completed",
        "items_processed": items_processed,
        "summary": summary,
    }


def list_notifications(
    db: Session,
    *,
    unread_only: bool = False,
    alert_type: str | None = None,
    severity: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    stmt = select(Notification).order_by(desc(Notification.created_at))
    all_rows = db.scalars(stmt).all()
    unread_count = sum(1 for n in all_rows if not n.is_read)

    filtered = [
        n
        for n in all_rows
        if (not unread_only or not n.is_read)
        and (alert_type is None or n.alert_type == alert_type)
        and (severity is None or n.severity == severity)
    ][:limit]

    return {
        "total": len(filtered),
        "unread_count": unread_count,
        "severity_breakdown": dict(Counter(n.severity for n in all_rows)),
        "items": [
            {
                "id": str(n.id),
                "alert_type": n.alert_type,
                "severity": n.severity,
                "title": n.title,
                "message": n.message,
                "entity_type": n.entity_type,
                "entity_id": n.entity_id,
                "is_read": n.is_read,
                "read_at": n.read_at.isoformat() if n.read_at else None,
                "created_at": n.created_at.isoformat(),
            }
            for n in filtered
        ],
    }


def mark_notification_read(db: Session, *, notification_id: uuid.UUID) -> dict[str, Any]:
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise DomainNotFoundError("Notification not found")
    notif.is_read = True
    notif.read_at = datetime.now(UTC)
    db.commit()
    db.refresh(notif)
    return {
        "id": str(notif.id),
        "is_read": notif.is_read,
        "read_at": notif.read_at.isoformat() if notif.read_at else None,
    }


def list_workflow_executions(db: Session, *, limit: int = 50) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(WorkflowExecution).order_by(desc(WorkflowExecution.started_at)).limit(limit)
    ).all()
    return [
        {
            "id": str(w.id),
            "workflow_name": w.workflow_name,
            "trigger_type": w.trigger_type,
            "status": w.status,
            "started_at": w.started_at.isoformat(),
            "completed_at": w.completed_at.isoformat() if w.completed_at else None,
            "items_processed": w.items_processed,
            "summary": w.summary,
        }
        for w in rows
    ]
