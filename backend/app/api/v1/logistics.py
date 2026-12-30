"""Reverse logistics pickup scheduling, courier SLA, and shipment status endpoints."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.operations import ShipmentCreate, ShipmentOut, ShipmentStatusUpdate
from app.services import logistics_service

router = APIRouter(prefix="/logistics", tags=["logistics"])


@router.get("")
def get_logistics_overview(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return logistics_service.compute_logistics_overview(db, limit=limit)


@router.post("/shipments", response_model=ShipmentOut, status_code=201)
def post_pickup_schedule(
    payload: ShipmentCreate,
    actor: User = Depends(require_permissions("logistics:write")),
    db: Session = Depends(get_db),
) -> ShipmentOut:
    return logistics_service.schedule_return_pickup(db, payload=payload, actor=actor)


@router.patch("/shipments/{shipment_id}/status", response_model=ShipmentOut)
def patch_shipment_status(
    shipment_id: uuid.UUID,
    payload: ShipmentStatusUpdate,
    actor: User = Depends(require_permissions("logistics:write")),
    db: Session = Depends(get_db),
) -> ShipmentOut:
    return logistics_service.update_shipment_status(
        db, shipment_id=shipment_id, payload=payload, actor=actor
    )
