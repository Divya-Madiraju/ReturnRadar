"""Inventory recovery adjustments connecting QC outcomes to warehouse stock."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError
from app.models.auth import User
from app.models.catalog import Inventory, Product, Warehouse
from app.models.returns import ReturnItem
from app.services.auth_service import record_audit_event

GRADE_RECOVERY_RATES: dict[str, Decimal] = {
    "like_new": Decimal("0.92"),
    "minor_wear": Decimal("0.72"),
    "repairable": Decimal("0.38"),
    "damaged": Decimal("0.00"),
}


class InventoryRecoveryRequest(BaseModel):
    return_item_id: uuid.UUID
    warehouse_id: uuid.UUID
    disposition: str = Field(pattern="^(restock|repair|quarantine|dispose)$")
    condition_grade: str = Field(
        default="like_new", pattern="^(like_new|minor_wear|repairable|damaged)$"
    )


class InventoryRecoveryResponse(BaseModel):
    return_item_id: uuid.UUID
    warehouse_id: uuid.UUID
    disposition: str
    recovery_value: Decimal
    available_qty: int
    quarantine_qty: int
    damaged_qty: int


def apply_inventory_recovery(
    db: Session, *, payload: InventoryRecoveryRequest, actor: User
) -> InventoryRecoveryResponse:
    """Update warehouse inventory buckets and return_item recovery value after QC."""
    item = db.get(ReturnItem, payload.return_item_id)
    if item is None:
        raise DomainNotFoundError("Return item not found")
    if db.get(Warehouse, payload.warehouse_id) is None:
        raise DomainNotFoundError("Warehouse not found")

    inv = db.scalar(
        select(Inventory).where(
            Inventory.product_id == item.product_id,
            Inventory.warehouse_id == payload.warehouse_id,
        )
    )
    if inv is None:
        inv = Inventory(
            product_id=item.product_id,
            warehouse_id=payload.warehouse_id,
            available_qty=0,
            reserved_qty=0,
            quarantine_qty=0,
            damaged_qty=0,
        )
        db.add(inv)
        db.flush()

    qty = item.quantity
    if payload.disposition == "restock":
        inv.available_qty += qty
        inv.last_restocked_at = datetime.now(UTC)
        item.restocked_qty = qty
    elif payload.disposition in {"repair", "quarantine"}:
        inv.quarantine_qty += qty
        item.restocked_qty = 0
    else:
        inv.damaged_qty += qty
        item.restocked_qty = 0

    rate = GRADE_RECOVERY_RATES.get(payload.condition_grade, Decimal("0.00"))
    product = db.get(Product, item.product_id)
    unit_ref = product.unit_price if product else item.unit_price
    item.recovery_value = (unit_ref * Decimal(qty) * rate).quantize(Decimal("0.01"))

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="inventory.recovery_applied",
        entity_type="inventory",
        entity_id=str(inv.id),
        details={
            "return_item_id": str(item.id),
            "disposition": payload.disposition,
            "recovery_value": str(item.recovery_value),
        },
    )
    db.commit()
    db.refresh(inv)
    return InventoryRecoveryResponse(
        return_item_id=item.id,
        warehouse_id=payload.warehouse_id,
        disposition=payload.disposition,
        recovery_value=item.recovery_value,
        available_qty=inv.available_qty,
        quarantine_qty=inv.quarantine_qty,
        damaged_qty=inv.damaged_qty,
    )
