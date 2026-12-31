"""Return request registration, policy checks, filtering, and lifecycle transition service."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import DomainNotFoundError, DomainValidationError
from app.core.pagination import PageParams, PaginatedResponse, apply_sorting, paginate_query
from app.core.redis_client import invalidate_analytics_cache
from app.models.auth import User
from app.models.catalog import Product
from app.models.orders import Order, OrderItem
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.returns import ReturnRequestCreate, ReturnRequestOut, ReturnStatusTransition
from app.services.auth_service import record_audit_event
from app.services.policy_service import evaluate_return_eligibility, record_policy_violation
from app.services.reason_taxonomy_service import ensure_default_return_reasons
from app.services.return_workflow import apply_return_transition


def _already_returned_qty(db: Session, order_item_id: uuid.UUID) -> int:
    stmt = (
        select(func.coalesce(func.sum(ReturnItem.quantity), 0))
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .where(ReturnItem.order_item_id == order_item_id, ReturnRequest.status != "Rejected")
    )
    return int(db.scalar(stmt) or 0)


def create_return_request(
    db: Session, payload: ReturnRequestCreate, actor: User
) -> ReturnRequestOut:
    """Register a return request after validating order items and return policy."""
    order = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == payload.order_id)
    )
    if order is None:
        raise DomainNotFoundError("Order not found")

    reasons_by_code = ensure_default_return_reasons(db)
    primary_reason = reasons_by_code.get(payload.primary_reason_code)
    if primary_reason is None:
        raise DomainNotFoundError(f"Unknown return reason '{payload.primary_reason_code}'")

    order_items_by_id = {oi.id: oi for oi in order.items}
    now = datetime.now(UTC)
    ref_date = order.delivered_at or order.order_date
    if ref_date.tzinfo is None:
        ref_date = ref_date.replace(tzinfo=UTC)
    days_since_delivery = max(0, (now - ref_date).days)

    return_items: list[ReturnItem] = []
    policy_violations_collected: list[tuple[uuid.UUID | None, str]] = []

    for item_req in payload.items:
        oi: OrderItem | None = order_items_by_id.get(item_req.order_item_id)
        if oi is None:
            raise DomainNotFoundError(
                f"Order item '{item_req.order_item_id}' does not belong to order"
            )
        prior_qty = _already_returned_qty(db, oi.id)
        if prior_qty + item_req.quantity > oi.quantity:
            raise DomainValidationError(
                f"Requested return qty ({item_req.quantity}) exceeds remaining returnable "
                f"qty ({oi.quantity - prior_qty})"
            )

        reason = reasons_by_code.get(item_req.reason_code)
        if reason is None:
            raise DomainNotFoundError(f"Unknown return reason '{item_req.reason_code}'")

        product = db.get(Product, oi.product_id)
        assert product is not None
        eval_res = evaluate_return_eligibility(
            db,
            product=product,
            resolution_type=payload.resolution_type,
            days_since_delivery=days_since_delivery,
            condition_reported=item_req.condition_reported,
        )
        if not eval_res.eligible:
            if not payload.policy_override_reason:
                raise DomainValidationError("; ".join(eval_res.violations))
            for v in eval_res.violations:
                policy_violations_collected.append((eval_res.applied_policy_id, v))

        est_recovery = oi.unit_price * Decimal(item_req.quantity) * Decimal("0.55")
        return_items.append(
            ReturnItem(
                order_item_id=oi.id,
                product_id=product.id,
                reason_id=reason.id,
                quantity=item_req.quantity,
                unit_price=oi.unit_price,
                condition_reported=item_req.condition_reported,
                batch_code=product.batch_code,
                recovery_value=est_recovery.quantize(Decimal("0.01")),
                processing_cost=Decimal("4.50"),
            )
        )

    suffix = uuid.uuid4().hex[:8].upper()
    return_number = f"RR-{now.strftime('%Y%m%d')}-{suffix}"
    req = ReturnRequest(
        return_number=return_number,
        order_id=order.id,
        customer_id=order.customer_id,
        primary_reason_id=primary_reason.id,
        assigned_agent_id=actor.id,
        status="Requested",
        resolution_type=payload.resolution_type,
        requested_at=now,
        policy_eligible=len(policy_violations_collected) == 0,
        policy_override_reason=payload.policy_override_reason,
        notes=payload.notes,
        status_history=[
            {
                "from_status": None,
                "to_status": "Requested",
                "changed_at": now.isoformat(),
                "changed_by": actor.email,
                "note": "Return request registered",
            }
        ],
        items=return_items,
    )
    db.add(req)
    db.flush()

    for pol_id, detail in policy_violations_collected:
        record_policy_violation(
            db,
            return_request_id=req.id,
            policy_id=pol_id,
            violation_type="policy_override",
            details=detail,
            severity="medium",
        )

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="return.created",
        entity_type="return_request",
        entity_id=str(req.id),
        details={"return_number": return_number, "policy_eligible": req.policy_eligible},
    )
    db.commit()
    invalidate_analytics_cache()
    return get_return_request(db, req.id)


def list_return_requests(
    db: Session,
    *,
    params: PageParams,
    status: str | None = None,
    reason_code: str | None = None,
    customer_id: uuid.UUID | None = None,
    product_id: uuid.UUID | None = None,
    search: str | None = None,
) -> PaginatedResponse[ReturnRequestOut]:
    stmt = select(ReturnRequest).options(selectinload(ReturnRequest.items))
    if status:
        stmt = stmt.where(ReturnRequest.status == status)
    if customer_id:
        stmt = stmt.where(ReturnRequest.customer_id == customer_id)
    if search:
        stmt = stmt.where(ReturnRequest.return_number.ilike(f"%{search}%"))
    if reason_code:
        stmt = stmt.join(
            ReturnReason, ReturnRequest.primary_reason_id == ReturnReason.id
        ).where(ReturnReason.code == reason_code)
    if product_id:
        stmt = stmt.join(ReturnItem, ReturnRequest.id == ReturnItem.return_request_id).where(
            ReturnItem.product_id == product_id
        )

    stmt = apply_sorting(
        stmt,
        sort_by=params.sort_by,
        sort_dir=params.sort_dir,
        allowed_columns={
            "requested_at": ReturnRequest.requested_at,
            "status": ReturnRequest.status,
            "return_number": ReturnRequest.return_number,
        },
        default_order=ReturnRequest.requested_at.desc(),
    )
    return paginate_query(db, stmt, params=params, serializer=ReturnRequestOut.model_validate)


def get_return_request(db: Session, return_id: uuid.UUID) -> ReturnRequestOut:
    req = db.scalar(
        select(ReturnRequest)
        .options(selectinload(ReturnRequest.items))
        .where(ReturnRequest.id == return_id)
    )
    if req is None:
        raise DomainNotFoundError("Return request not found")
    return ReturnRequestOut.model_validate(req)


def transition_return_request(
    db: Session,
    *,
    return_id: uuid.UUID,
    payload: ReturnStatusTransition,
    actor: User,
) -> ReturnRequestOut:
    req = db.scalar(
        select(ReturnRequest)
        .options(selectinload(ReturnRequest.items))
        .where(ReturnRequest.id == return_id)
    )
    if req is None:
        raise DomainNotFoundError("Return request not found")

    prev = req.status
    apply_return_transition(
        req,
        target_status=payload.target_status,
        actor_email=actor.email,
        note=payload.note,
    )
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="return.status_changed",
        entity_type="return_request",
        entity_id=str(req.id),
        details={"from": prev, "to": payload.target_status},
    )
    db.commit()
    invalidate_analytics_cache()
    return get_return_request(db, req.id)
