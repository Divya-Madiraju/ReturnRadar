"""Return policy, policy version history, and policy violation schemas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReturnPolicyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scope: str = Field(default="global", pattern="^(global|category|product)$")
    category_id: uuid.UUID | None = None
    product_id: uuid.UUID | None = None
    return_window_days: int = Field(default=30, ge=0, le=365)
    allow_refund: bool = True
    allow_exchange: bool = True
    allow_replacement: bool = True
    restocking_fee_pct: Decimal = Field(default=Decimal("0.00"), ge=0, le=50)
    required_condition: str = Field(default="original_packaging", max_length=48)
    change_reason: str | None = Field(default="Initial policy creation", max_length=255)


class ReturnPolicyUpdate(BaseModel):
    return_window_days: int | None = Field(default=None, ge=0, le=365)
    allow_refund: bool | None = None
    allow_exchange: bool | None = None
    allow_replacement: bool | None = None
    restocking_fee_pct: Decimal | None = Field(default=None, ge=0, le=50)
    required_condition: str | None = Field(default=None, max_length=48)
    is_active: bool | None = None
    change_reason: str = Field(min_length=3, max_length=255)


class ReturnPolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    scope: str
    category_id: uuid.UUID | None = None
    product_id: uuid.UUID | None = None
    return_window_days: int
    allow_refund: bool
    allow_exchange: bool
    allow_replacement: bool
    restocking_fee_pct: Decimal
    required_condition: str
    active_version: int
    is_active: bool


class PolicyVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    policy_id: uuid.UUID
    version_number: int
    config_snapshot: dict[str, Any]
    changed_by_user_id: uuid.UUID | None = None
    change_reason: str | None = None
    created_at: datetime


class PolicyViolationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    return_request_id: uuid.UUID
    policy_id: uuid.UUID | None = None
    violation_type: str
    severity: str
    details: str
    resolved: bool
    created_at: datetime


class PolicyEvaluationRequest(BaseModel):
    product_id: uuid.UUID
    resolution_type: str = Field(default="refund", pattern="^(refund|exchange|replacement)$")
    days_since_delivery: int = Field(ge=0)
    condition_reported: str = "unopened"


class PolicyEvaluationResult(BaseModel):
    eligible: bool
    applied_policy_id: uuid.UUID | None = None
    applied_policy_name: str
    applied_scope: str
    return_window_days: int
    restocking_fee_pct: Decimal
    violations: list[str]
