"""Schemas for QC inspections, product defects, and reverse logistics shipments."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class InspectionCreate(BaseModel):
    return_request_id: uuid.UUID
    return_item_id: uuid.UUID
    condition_grade: str = Field(pattern="^(like_new|minor_wear|repairable|damaged)$")
    qc_decision: str = Field(pattern="^(restock|repair|dispose|quarantine)$")
    warehouse_id: uuid.UUID | None = None
    notes: str | None = None
    defect_code: str | None = Field(default=None, max_length=48)
    defect_severity: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    defect_description: str | None = None


class InspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    return_request_id: uuid.UUID
    return_item_id: uuid.UUID
    inspector_id: uuid.UUID | None = None
    condition_grade: str
    qc_decision: str
    restock_eligible: bool
    repair_eligible: bool
    disposal_required: bool
    recovery_estimate: Decimal
    photo_paths: list[str] | None = None
    notes: str | None = None
    inspected_at: datetime


class DefectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    product_id: uuid.UUID
    supplier_id: uuid.UUID
    inspection_id: uuid.UUID | None = None
    defect_code: str
    severity: str
    batch_code: str | None = None
    description: str | None = None
    created_at: datetime


class ShipmentCreate(BaseModel):
    return_request_id: uuid.UUID
    warehouse_id: uuid.UUID | None = None
    courier: str = Field(min_length=2, max_length=64)
    shipping_cost: Decimal = Field(default=Decimal("8.50"), ge=0)
    reverse_logistics_cost: Decimal = Field(default=Decimal("4.00"), ge=0)


class ShipmentStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(pickup_scheduled|in_transit|received|pickup_failed)$"
    )
    failure_reason: str | None = Field(default=None, max_length=255)


class ShipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    return_request_id: uuid.UUID
    warehouse_id: uuid.UUID | None = None
    tracking_number: str
    courier: str
    status: str
    pickup_scheduled_at: datetime | None = None
    picked_up_at: datetime | None = None
    received_at: datetime | None = None
    pickup_failed: bool
    failure_reason: str | None = None
    shipping_cost: Decimal
    reverse_logistics_cost: Decimal
    transit_hours: Decimal | None = None
