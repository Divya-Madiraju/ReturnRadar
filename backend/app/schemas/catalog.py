"""Schemas for categories, brands, suppliers, products, warehouses, and inventory."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    slug: str = Field(min_length=2, max_length=100)
    description: str | None = None
    default_return_window_days: int = Field(default=30, ge=0, le=365)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    slug: str
    description: str | None = None
    default_return_window_days: int


class BrandCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120)
    country: str | None = None
    quality_tier: str = Field(default="standard", max_length=32)


class BrandOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    slug: str
    country: str | None = None
    quality_tier: str


class SupplierCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=150)
    contact_email: str | None = None
    region: str = "North America"
    lead_time_days: int = Field(default=7, ge=1, le=180)
    reliability_score: Decimal = Field(default=Decimal("90.00"), ge=0, le=100)


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    contact_email: str | None = None
    region: str
    lead_time_days: int
    reliability_score: Decimal
    is_active: bool


class ProductCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=200)
    category_id: uuid.UUID
    brand_id: uuid.UUID
    supplier_id: uuid.UUID
    batch_code: str | None = None
    unit_price: Decimal = Field(ge=0)
    unit_cost: Decimal = Field(ge=0)
    average_rating: Decimal = Field(default=Decimal("4.20"), ge=1, le=5)
    weight_kg: Decimal = Field(default=Decimal("0.500"), ge=0)
    description_accuracy_score: Decimal = Field(default=Decimal("0.90"), ge=0, le=1)
    has_sizing_chart: bool = True
    is_returnable: bool = True
    launch_date: date | None = None
    description: str | None = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    sku: str
    name: str
    category_id: uuid.UUID
    brand_id: uuid.UUID
    supplier_id: uuid.UUID
    batch_code: str | None = None
    unit_price: Decimal
    unit_cost: Decimal
    average_rating: Decimal
    rating_count: int
    weight_kg: Decimal
    description_accuracy_score: Decimal
    has_sizing_chart: bool
    is_returnable: bool
    launch_date: date | None = None


class WarehouseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    city: str = Field(min_length=2, max_length=80)
    region: str = Field(min_length=2, max_length=80)
    capacity_units: int = Field(default=10000, ge=1)


class WarehouseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    city: str
    region: str
    capacity_units: int
    is_active: bool


class InventoryUpsert(BaseModel):
    product_id: uuid.UUID
    warehouse_id: uuid.UUID
    available_qty: int = Field(ge=0)
    reserved_qty: int = Field(default=0, ge=0)
    quarantine_qty: int = Field(default=0, ge=0)
    damaged_qty: int = Field(default=0, ge=0)


class InventoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    product_id: uuid.UUID
    warehouse_id: uuid.UUID
    available_qty: int
    reserved_qty: int
    quarantine_qty: int
    damaged_qty: int
    last_restocked_at: datetime | None = None
