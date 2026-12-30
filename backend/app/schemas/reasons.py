"""Schemas for return reason taxonomy and free-text reason classification."""

import uuid

from pydantic import BaseModel, ConfigDict, Field


class ReturnReasonCreate(BaseModel):
    code: str = Field(min_length=2, max_length=48)
    name: str = Field(min_length=2, max_length=120)
    category_group: str = Field(min_length=2, max_length=48)
    owner_domain: str = Field(default="operations", max_length=48)
    is_preventable: bool = True
    description: str | None = None


class ReturnReasonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    category_group: str
    owner_domain: str
    is_preventable: bool
    description: str | None = None


class ReasonClassifyRequest(BaseModel):
    text: str = Field(min_length=2, max_length=2000)


class ReasonClassifyResponse(BaseModel):
    reason_code: str
    reason_name: str
    category_group: str
    confidence: float
    matched_keywords: list[str]
