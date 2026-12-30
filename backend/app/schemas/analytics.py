"""Shared analytics filter parameters and metadata schemas."""

import uuid
from datetime import UTC, date, datetime, time

from fastapi import Query
from pydantic import BaseModel


class AnalyticsFilterParams(BaseModel):
    """Typed container capturing all 9 global BI filter dimensions."""

    date_from: date | None = None
    date_to: date | None = None
    product_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None
    supplier_id: uuid.UUID | None = None
    customer_id: uuid.UUID | None = None
    status: str | None = None
    reason_code: str | None = None
    sales_channel: str | None = None

    @property
    def start_dt(self) -> datetime | None:
        if self.date_from is None:
            return None
        return datetime.combine(self.date_from, time.min, tzinfo=UTC)

    @property
    def end_dt(self) -> datetime | None:
        if self.date_to is None:
            return None
        return datetime.combine(self.date_to, time.max, tzinfo=UTC)

    def to_cache_dict(self) -> dict[str, str | None]:
        return {k: (str(v) if v is not None else None) for k, v in self.model_dump().items()}


def get_analytics_filters(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    product_id: uuid.UUID | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    brand_id: uuid.UUID | None = Query(default=None),
    supplier_id: uuid.UUID | None = Query(default=None),
    customer_id: uuid.UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    reason_code: str | None = Query(default=None),
    sales_channel: str | None = Query(default=None),
) -> AnalyticsFilterParams:
    """FastAPI dependency parsing global BI filter query parameters."""
    return AnalyticsFilterParams(
        date_from=date_from,
        date_to=date_to,
        product_id=product_id,
        category_id=category_id,
        brand_id=brand_id,
        supplier_id=supplier_id,
        customer_id=customer_id,
        status=status,
        reason_code=reason_code,
        sales_channel=sales_channel,
    )


class FilterOptionItem(BaseModel):
    value: str
    label: str


class FilterOptionsResponse(BaseModel):
    categories: list[FilterOptionItem]
    brands: list[FilterOptionItem]
    suppliers: list[FilterOptionItem]
    products: list[FilterOptionItem]
    statuses: list[str]
    reasons: list[FilterOptionItem]
    channels: list[str]
