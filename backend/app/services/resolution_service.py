"""Replacement and variant/cross-SKU exchange management service."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError, DomainValidationError
from app.models.auth import User
from app.models.catalog import Product
from app.models.returns import Exchange, Replacement, ReturnRequest
from app.schemas.returns import (
    ExchangeCreate,
    ExchangeOut,
    ReplacementCreate,
    ReplacementOut,
)
from app.services.auth_service import record_audit_event


def _require_open_return(db: Session, return_id: uuid.UUID) -> ReturnRequest:
    req = db.get(ReturnRequest, return_id)
    if req is None:
        raise DomainNotFoundError("Return request not found")
    if req.status == "Rejected":
        raise DomainValidationError("Cannot process replacement or exchange for rejected return")
    return req


def create_replacement(
    db: Session, *, return_id: uuid.UUID, payload: ReplacementCreate, actor: User
) -> ReplacementOut:
    req = _require_open_return(db, return_id)
    if not db.get(Product, payload.original_product_id):
        raise DomainNotFoundError("Original product not found")
    if not db.get(Product, payload.replacement_product_id):
        raise DomainNotFoundError("Replacement product not found")

    now = datetime.now(UTC)
    rep = Replacement(
        return_request_id=req.id,
        original_product_id=payload.original_product_id,
        replacement_product_id=payload.replacement_product_id,
        quantity=payload.quantity,
        fulfillment_cost=payload.fulfillment_cost,
        status="dispatched",
        shipped_at=now,
    )
    db.add(rep)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="return.replacement_created",
        entity_type="replacement",
        entity_id=str(req.id),
        details={"quantity": payload.quantity, "cost": str(payload.fulfillment_cost)},
    )
    db.commit()
    db.refresh(rep)
    return ReplacementOut.model_validate(rep)


def list_replacements(db: Session, *, return_id: uuid.UUID) -> list[ReplacementOut]:
    rows = db.scalars(
        select(Replacement)
        .where(Replacement.return_request_id == return_id)
        .order_by(Replacement.created_at.desc())
    ).all()
    return [ReplacementOut.model_validate(r) for r in rows]


def create_exchange(
    db: Session, *, return_id: uuid.UUID, payload: ExchangeCreate, actor: User
) -> ExchangeOut:
    req = _require_open_return(db, return_id)
    orig = db.get(Product, payload.original_product_id)
    new_prod = db.get(Product, payload.new_product_id)
    if orig is None or new_prod is None:
        raise DomainNotFoundError("Product referenced in exchange was not found")

    price_diff = payload.price_difference
    if price_diff == Decimal("0.00"):
        price_diff = (new_prod.unit_price - orig.unit_price) * Decimal(payload.quantity)

    now = datetime.now(UTC)
    exc = Exchange(
        return_request_id=req.id,
        original_product_id=orig.id,
        new_product_id=new_prod.id,
        quantity=payload.quantity,
        price_difference=price_diff.quantize(Decimal("0.01")),
        status="completed",
        completed_at=now,
    )
    db.add(exc)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="return.exchange_created",
        entity_type="exchange",
        entity_id=str(req.id),
        details={"price_difference": str(exc.price_difference)},
    )
    db.commit()
    db.refresh(exc)
    return ExchangeOut.model_validate(exc)


def list_exchanges(db: Session, *, return_id: uuid.UUID) -> list[ExchangeOut]:
    rows = db.scalars(
        select(Exchange)
        .where(Exchange.return_request_id == return_id)
        .order_by(Exchange.created_at.desc())
    ).all()
    return [ExchangeOut.model_validate(r) for r in rows]
