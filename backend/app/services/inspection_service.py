"""Section 9: Quality control inspection, defect tracking, and recovery estimation service."""

from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError
from app.models.auth import User
from app.models.catalog import Product
from app.models.operations import ProductDefect, ProductInspection
from app.models.returns import ReturnItem, ReturnRequest
from app.schemas.operations import DefectOut, InspectionCreate, InspectionOut
from app.services.auth_service import record_audit_event
from app.services.inventory_recovery_service import (
    GRADE_RECOVERY_RATES,
    InventoryRecoveryRequest,
    apply_inventory_recovery,
)


def create_inspection(
    db: Session, *, payload: InspectionCreate, actor: User
) -> InspectionOut:
    """Record QC inspection outcome, update return item recovery, and optionally log defects."""
    req = db.get(ReturnRequest, payload.return_request_id)
    item = db.get(ReturnItem, payload.return_item_id)
    if req is None or item is None or item.return_request_id != req.id:
        raise DomainNotFoundError("Return request or matching return item not found")

    product = db.get(Product, item.product_id)
    if product is None:
        raise DomainNotFoundError("Product not found")

    rate = GRADE_RECOVERY_RATES.get(payload.condition_grade, Decimal("0.00"))
    est_recovery = (product.unit_price * Decimal(item.quantity) * rate).quantize(Decimal("0.01"))
    item.recovery_value = est_recovery

    insp = ProductInspection(
        return_request_id=req.id,
        return_item_id=item.id,
        inspector_id=actor.id,
        condition_grade=payload.condition_grade,
        qc_decision=payload.qc_decision,
        restock_eligible=(payload.qc_decision == "restock"),
        repair_eligible=(payload.qc_decision == "repair"),
        disposal_required=(payload.qc_decision == "dispose"),
        recovery_estimate=est_recovery,
        notes=payload.notes,
        inspected_at=datetime.now(UTC),
    )
    db.add(insp)
    db.flush()

    if payload.defect_code:
        db.add(
            ProductDefect(
                product_id=product.id,
                supplier_id=product.supplier_id,
                inspection_id=insp.id,
                defect_code=payload.defect_code.upper(),
                severity=payload.defect_severity,
                batch_code=product.batch_code,
                description=payload.defect_description or payload.notes,
            )
        )

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="inspection.recorded",
        entity_type="product_inspection",
        entity_id=str(insp.id),
        details={
            "grade": payload.condition_grade,
            "decision": payload.qc_decision,
            "defect_code": payload.defect_code,
        },
    )
    db.commit()
    db.refresh(insp)

    if payload.warehouse_id is not None:
        apply_inventory_recovery(
            db,
            payload=InventoryRecoveryRequest(
                return_item_id=item.id,
                warehouse_id=payload.warehouse_id,
                disposition=payload.qc_decision,
                condition_grade=payload.condition_grade,
            ),
            actor=actor,
        )

    return InspectionOut.model_validate(insp)


def list_inspections(
    db: Session, *, decision: str | None = None, limit: int = 100
) -> dict[str, Any]:
    stmt = select(ProductInspection).order_by(desc(ProductInspection.inspected_at)).limit(limit)
    if decision:
        stmt = stmt.where(ProductInspection.qc_decision == decision)
    rows = db.scalars(stmt).all()

    all_rows = db.scalars(select(ProductInspection)).all()
    grade_counts = Counter(r.condition_grade for r in all_rows)
    decision_counts = Counter(r.qc_decision for r in all_rows)

    pending_queue = db.scalars(
        select(ReturnRequest)
        .where(ReturnRequest.status.in_(["Received", "Inspection Pending"]))
        .order_by(ReturnRequest.requested_at.asc())
        .limit(50)
    ).all()

    return {
        "items": [InspectionOut.model_validate(r) for r in rows],
        "summary": {
            "total_inspections": len(all_rows),
            "by_grade": dict(grade_counts),
            "by_decision": dict(decision_counts),
            "pending_inspection_count": len(pending_queue),
        },
        "pending_queue": [
            {
                "return_id": str(r.id),
                "return_number": r.return_number,
                "status": r.status,
                "requested_at": r.requested_at.isoformat(),
            }
            for r in pending_queue
        ],
    }


def list_defects(db: Session, *, limit: int = 100) -> list[DefectOut]:
    rows = db.scalars(
        select(ProductDefect).order_by(desc(ProductDefect.created_at)).limit(limit)
    ).all()
    return [DefectOut.model_validate(r) for r in rows]
