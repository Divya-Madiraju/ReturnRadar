"""Analytics router package exposing shared filter metadata."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.analytics import (
    AnalyticsFilterParams,
    FilterOptionsResponse,
    get_analytics_filters,
)
from app.services.analytics_filters import get_filter_options
from app.services.customer_intelligence import (
    compute_customer_intelligence,
    get_customer_return_history,
)
from app.services.financial_analytics import (
    compute_financial_analytics,
    compute_financial_timeseries,
)
from app.services.product_analytics import compute_product_analytics, get_product_drilldown
from app.services.reason_analytics import compute_reason_analytics
from app.services.supplier_analytics import compute_supplier_analytics, get_supplier_detail
from app.services.trend_analytics import compute_trend_analytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/filters", response_model=FilterOptionsResponse)
def read_filter_options(
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> FilterOptionsResponse:
    return get_filter_options(db)


@router.get("/reasons")
def read_reason_analytics(
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_reason_analytics(db, filters)


@router.get("/products")
def read_product_analytics(
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_product_analytics(db, filters)


@router.get("/products/{product_id}")
def read_product_drilldown(
    product_id: uuid.UUID,
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_product_drilldown(db, product_id)


@router.get("/customers")
def read_customer_intelligence(
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_customer_intelligence(db, viewer=current_user, filters=filters)


@router.get("/customers/{customer_id}")
def read_customer_history(
    customer_id: uuid.UUID,
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_customer_return_history(db, customer_id, viewer=current_user)


@router.get("/suppliers")
def read_supplier_analytics(
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_supplier_analytics(db, filters)


@router.get("/suppliers/{supplier_id}")
def read_supplier_detail(
    supplier_id: uuid.UUID,
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_supplier_detail(db, supplier_id)


@router.get("/trends")
def read_trend_analytics(
    granularity: str = Query(default="monthly", pattern="^(daily|weekly|monthly)$"),
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_trend_analytics(db, filters=filters, granularity=granularity)


@router.get("/financials")
def read_financial_analytics(
    period: str = Query(default="monthly", pattern="^(daily|weekly|monthly)$"),
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    _: User = Depends(require_permissions("financials:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = compute_financial_analytics(db, filters)
    data["timeseries"] = compute_financial_timeseries(db, filters=filters, period=period)
    data["period"] = period
    return data
