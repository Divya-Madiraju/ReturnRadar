"""Refund calculation, restocking fee evaluation, and payout processing service."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import DomainConflictError, DomainNotFoundError, DomainValidationError
from app.core.redis_client import invalidate_analytics_cache
from app.models.auth import User
from app.models.catalog import Product
from app.models.returns import Refund, ReturnRequest
from app.schemas.returns import RefundCreate, RefundOut
from app.services.auth_service import record_audit_event
from app.services.policy_service import resolve_effective_policy


def calculate_refund_breakdown(
    db: Session,
    return_request: ReturnRequest,
    *,
    restocking_fee_override: Decimal | None = None,
    shipping_deducted: Decimal = Decimal("0.00"),
    processing_cost: Decimal = Decimal("4.50"),
) -> dict[str, Decimal]:
    """Compute gross returned value, restocking fee, recovery value, and net payout."""
    gross_value = Decimal("0.00")
    recovery_value = Decimal("0.00")
    restocking_fee = Decimal("0.00")

    for item in return_request.items:
        line_val = item.unit_price * Decimal(item.quantity)
        gross_value += line_val
        recovery_value += item.recovery_value
        if restocking_fee_override is None:
            product = db.get(Product, item.product_id)
            if product is not None:
                pol = resolve_effective_policy(db, product)
                if pol and pol.restocking_fee_pct > 0:
                    restocking_fee += (line_val * pol.restocking_fee_pct / Decimal("100"))

    if restocking_fee_override is not None:
        restocking_fee = restocking_fee_override

    restocking_fee = restocking_fee.quantize(Decimal("0.01"))
    net_refund = max(
        Decimal("0.00"),
        (gross_value - restocking_fee - shipping_deducted).quantize(Decimal("0.01")),
    )
    net_economic_impact = (
        net_refund + processing_cost - recovery_value
    ).quantize(Decimal("0.01"))
    return {
        "gross_value": gross_value.quantize(Decimal("0.01")),
        "restocking_fee": restocking_fee,
        "shipping_deducted": shipping_deducted.quantize(Decimal("0.01")),
        "net_refund": net_refund,
        "recovery_value": recovery_value.quantize(Decimal("0.01")),
        "processing_cost": processing_cost.quantize(Decimal("0.01")),
        "net_economic_impact": net_economic_impact,
    }


def process_refund(
    db: Session,
    *,
    return_id: uuid.UUID,
    payload: RefundCreate,
    actor: User,
) -> RefundOut:
    """Create and process a refund record for an eligible return request."""
    req = db.scalar(
        select(ReturnRequest)
        .options(selectinload(ReturnRequest.items), selectinload(ReturnRequest.refunds))
        .where(ReturnRequest.id == return_id)
    )
    if req is None:
        raise DomainNotFoundError("Return request not found")
    if req.status == "Rejected":
        raise DomainValidationError("Cannot issue a refund for a rejected return request")
    if any(r.status == "completed" for r in req.refunds):
        raise DomainConflictError("A completed refund already exists for this return request")

    breakdown = calculate_refund_breakdown(
        db,
        req,
        restocking_fee_override=payload.restocking_fee,
        shipping_deducted=payload.shipping_deducted,
        processing_cost=payload.processing_cost,
    )
    now = datetime.now(UTC)
    ref = f"RFD-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    refund = Refund(
        return_request_id=req.id,
        amount=breakdown["net_refund"],
        currency="USD",
        refund_method=payload.refund_method,
        restocking_fee=breakdown["restocking_fee"],
        shipping_deducted=breakdown["shipping_deducted"],
        processing_cost=breakdown["processing_cost"],
        status="completed",
        processed_at=now,
        reference_number=ref,
    )
    db.add(refund)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="refund.processed",
        entity_type="refund",
        entity_id=ref,
        details={
            "return_id": str(req.id),
            "amount": str(refund.amount),
            "net_economic_impact": str(breakdown["net_economic_impact"]),
        },
    )
    db.commit()
    db.refresh(refund)
    invalidate_analytics_cache()
    return RefundOut.model_validate(refund)


def list_refunds(db: Session, *, return_id: uuid.UUID | None = None) -> list[RefundOut]:
    stmt = select(Refund).order_by(Refund.created_at.desc())
    if return_id is not None:
        stmt = stmt.where(Refund.return_request_id == return_id)
    rows = db.scalars(stmt).all()
    return [RefundOut.model_validate(r) for r in rows]
