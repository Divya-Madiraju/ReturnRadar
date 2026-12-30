"""Customer, order, and order line-item Pydantic schemas."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CustomerCreate(BaseModel):
    external_ref: str = Field(min_length=2, max_length=64)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    region: str = "North America"
    segment: str = "regular"
    acquisition_channel: str = "direct"
    account_age_days: int = Field(default=0, ge=0)


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    external_ref: str
    email: str
    full_name: str
    phone: str | None = None
    region: str
    segment: str
    acquisition_channel: str
    lifetime_value: Decimal
    account_age_days: int
    is_synthetic: bool


class OrderItemCreate(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1)
    unit_price: Decimal | None = Field(default=None, ge=0)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    size_ordered: str | None = None
    color_ordered: str | None = None


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    product_id: uuid.UUID
    quantity: int
    unit_price: Decimal
    discount_amount: Decimal
    line_total: Decimal
    size_ordered: str | None = None
    color_ordered: str | None = None


class OrderCreate(BaseModel):
    order_number: str = Field(min_length=3, max_length=64)
    customer_id: uuid.UUID
    warehouse_id: uuid.UUID | None = None
    sales_channel: str = "web_store"
    shipping_carrier: str = "FastShip"
    order_date: datetime
    shipped_at: datetime | None = None
    delivered_at: datetime | None = None
    shipping_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    status: str = "delivered"
    payment_method: str = "card"
    items: list[OrderItemCreate] = Field(min_length=1)


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    order_number: str
    customer_id: uuid.UUID
    warehouse_id: uuid.UUID | None = None
    sales_channel: str
    shipping_carrier: str
    order_date: datetime
    shipped_at: datetime | None = None
    delivered_at: datetime | None = None
    delivery_duration_days: int | None = None
    total_amount: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    status: str
    payment_method: str
    items: list[OrderItemOut] = Field(default_factory=list)
