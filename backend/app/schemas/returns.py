"""Schemas for return requests, return items, status transitions, refunds, and exchanges."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReturnItemCreate(BaseModel):
    order_item_id: uuid.UUID
    reason_code: str = Field(min_length=2, max_length=48)
    quantity: int = Field(ge=1)
    condition_reported: str = Field(default="unopened", max_length=48)


class ReturnItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    order_item_id: uuid.UUID
    product_id: uuid.UUID
    reason_id: uuid.UUID
    quantity: int
    unit_price: Decimal
    condition_reported: str
    batch_code: str | None = None
    recovery_value: Decimal
    processing_cost: Decimal
    restocked_qty: int


class ReturnRequestCreate(BaseModel):
    order_id: uuid.UUID
    primary_reason_code: str = Field(min_length=2, max_length=48)
    resolution_type: str = Field(default="refund", pattern="^(refund|exchange|replacement)$")
    policy_override_reason: str | None = Field(default=None, max_length=255)
    notes: str | None = None
    items: list[ReturnItemCreate] = Field(min_length=1)


class ReturnStatusTransition(BaseModel):
    target_status: str = Field(min_length=2, max_length=32)
    note: str | None = Field(default=None, max_length=500)


class ReturnRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    return_number: str
    order_id: uuid.UUID
    customer_id: uuid.UUID
    primary_reason_id: uuid.UUID | None = None
    assigned_agent_id: uuid.UUID | None = None
    status: str
    resolution_type: str
    requested_at: datetime
    approved_at: datetime | None = None
    completed_at: datetime | None = None
    processing_hours: Decimal | None = None
    policy_eligible: bool
    policy_override_reason: str | None = None
    documentation_files: list[dict[str, Any]] | None = None
    status_history: list[dict[str, Any]] | None = None
    notes: str | None = None
    items: list[ReturnItemOut] = Field(default_factory=list)


class RefundCreate(BaseModel):
    refund_method: str = Field(default="original_payment", max_length=32)
    restocking_fee: Decimal | None = Field(default=None, ge=0)
    shipping_deducted: Decimal = Field(default=Decimal("0.00"), ge=0)
    processing_cost: Decimal = Field(default=Decimal("4.50"), ge=0)


class RefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    return_request_id: uuid.UUID
    amount: Decimal
    currency: str
    refund_method: str
    restocking_fee: Decimal
    shipping_deducted: Decimal
    processing_cost: Decimal
    status: str
    processed_at: datetime | None = None
    reference_number: str


class ReplacementCreate(BaseModel):
    original_product_id: uuid.UUID
    replacement_product_id: uuid.UUID
    quantity: int = Field(default=1, ge=1)
    fulfillment_cost: Decimal = Field(default=Decimal("8.00"), ge=0)


class ReplacementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    return_request_id: uuid.UUID
    original_product_id: uuid.UUID
    replacement_product_id: uuid.UUID
    quantity: int
    fulfillment_cost: Decimal
    status: str
    shipped_at: datetime | None = None


class ExchangeCreate(BaseModel):
    original_product_id: uuid.UUID
    new_product_id: uuid.UUID
    quantity: int = Field(default=1, ge=1)
    price_difference: Decimal = Decimal("0.00")


class ExchangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    return_request_id: uuid.UUID
    original_product_id: uuid.UUID
    new_product_id: uuid.UUID
    quantity: int
    price_difference: Decimal
    status: str
    completed_at: datetime | None = None
