"""Section 10: Reverse logistics pickup scheduling, courier SLA, and warehouse receiving."""

import uuid
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError
from app.models.auth import User
from app.models.catalog import Warehouse
from app.models.operations import ReturnShipment
from app.models.returns import ReturnRequest
from app.schemas.operations import ShipmentCreate, ShipmentOut, ShipmentStatusUpdate
from app.services.auth_service import record_audit_event


def schedule_return_pickup(
    db: Session, *, payload: ShipmentCreate, actor: User
) -> ShipmentOut:
    """Schedule a reverse logistics pickup for an approved return request."""
    req = db.get(ReturnRequest, payload.return_request_id)
    if req is None:
        raise DomainNotFoundError("Return request not found")
    if payload.warehouse_id and db.get(Warehouse, payload.warehouse_id) is None:
        raise DomainNotFoundError("Warehouse not found")

    now = datetime.now(UTC)
    tracking = f"RR-TRK-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    shipment = ReturnShipment(
        return_request_id=req.id,
        warehouse_id=payload.warehouse_id,
        tracking_number=tracking,
        courier=payload.courier,
        status="pickup_scheduled",
        pickup_scheduled_at=now,
        shipping_cost=payload.shipping_cost,
        reverse_logistics_cost=payload.reverse_logistics_cost,
    )
    db.add(shipment)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="logistics.pickup_scheduled",
        entity_type="return_shipment",
        entity_id=tracking,
        details={"courier": payload.courier, "return_id": str(req.id)},
    )
    db.commit()
    db.refresh(shipment)
    return ShipmentOut.model_validate(shipment)


def update_shipment_status(
    db: Session, *, shipment_id: uuid.UUID, payload: ShipmentStatusUpdate, actor: User
) -> ShipmentOut:
    """Update reverse shipment milestone and calculate transit duration on arrival."""
    shipment = db.get(ReturnShipment, shipment_id)
    if shipment is None:
        raise DomainNotFoundError("Return shipment not found")

    now = datetime.now(UTC)
    shipment.status = payload.status
    if payload.status == "in_transit" and shipment.picked_up_at is None:
        shipment.picked_up_at = now
    elif payload.status == "received":
        if shipment.picked_up_at is None:
            shipment.picked_up_at = shipment.pickup_scheduled_at or now
        shipment.received_at = now
        start = shipment.picked_up_at
        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)
        hours = max(0.5, (now - start).total_seconds() / 3600.0)
        shipment.transit_hours = Decimal(f"{hours:.2f}")
    elif payload.status == "pickup_failed":
        shipment.pickup_failed = True
        shipment.failure_reason = payload.failure_reason or "Customer unavailable at pickup window"

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="logistics.status_updated",
        entity_type="return_shipment",
        entity_id=shipment.tracking_number,
        details={"status": payload.status, "pickup_failed": shipment.pickup_failed},
    )
    db.commit()
    db.refresh(shipment)
    return ShipmentOut.model_validate(shipment)


def compute_logistics_overview(db: Session, *, limit: int = 100) -> dict[str, Any]:
    """Return shipment feed, courier SLA comparisons, warehouse receiving, and cost totals."""
    shipments = db.scalars(
        select(ReturnShipment).order_by(desc(ReturnShipment.created_at))
    ).all()
    warehouses = {w.id: w.name for w in db.scalars(select(Warehouse)).all()}

    courier_stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "shipments": 0,
            "failed_pickups": 0,
            "received": 0,
            "transit_hours_sum": 0.0,
            "transit_count": 0,
            "shipping_cost": 0.0,
            "reverse_cost": 0.0,
        }
    )
    wh_receiving: dict[str, int] = defaultdict(int)

    for s in shipments:
        c = courier_stats[s.courier]
        c["shipments"] += 1
        if s.pickup_failed:
            c["failed_pickups"] += 1
        if s.status == "received":
            c["received"] += 1
        if s.transit_hours is not None:
            c["transit_hours_sum"] += float(s.transit_hours)
            c["transit_count"] += 1
        c["shipping_cost"] += float(s.shipping_cost)
        c["reverse_cost"] += float(s.reverse_logistics_cost)
        if s.warehouse_id and s.warehouse_id in warehouses:
            wh_receiving[warehouses[s.warehouse_id]] += 1

    couriers_out = []
    for name, vals in sorted(courier_stats.items()):
        total = vals["shipments"]
        avg_transit = (
            round(vals["transit_hours_sum"] / vals["transit_count"], 1)
            if vals["transit_count"] > 0
            else 0.0
        )
        total_cost = round(vals["shipping_cost"] + vals["reverse_cost"], 2)
        couriers_out.append(
            {
                "courier": name,
                "shipments": total,
                "received": vals["received"],
                "failed_pickups": vals["failed_pickups"],
                "pickup_failure_rate_pct": round(
                    (vals["failed_pickups"] / total * 100.0) if total > 0 else 0.0, 2
                ),
                "avg_transit_hours": avg_transit,
                "total_shipping_cost": round(vals["shipping_cost"], 2),
                "total_reverse_logistics_cost": round(vals["reverse_cost"], 2),
                "avg_cost_per_shipment": round(total_cost / total if total > 0 else 0.0, 2),
            }
        )

    total_shipments = len(shipments)
    failed_total = sum(1 for s in shipments if s.pickup_failed)
    return {
        "shipments": [ShipmentOut.model_validate(s) for s in shipments[:limit]],
        "courier_performance": couriers_out,
        "warehouse_receiving": [
            {"warehouse": wh, "shipments": cnt}
            for wh, cnt in sorted(wh_receiving.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "summary": {
            "total_shipments": total_shipments,
            "failed_pickups": failed_total,
            "pickup_failure_rate_pct": round(
                (failed_total / total_shipments * 100.0) if total_shipments > 0 else 0.0, 2
            ),
            "total_logistics_spend": round(
                sum(float(s.shipping_cost) + float(s.reverse_logistics_cost) for s in shipments), 2
            ),
        },
    }
