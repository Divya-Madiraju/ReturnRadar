"""Shared SQLAlchemy filter builder and filter metadata provider for BI analytics."""

from typing import Any

from sqlalchemy import Select, distinct, select
from sqlalchemy.orm import Session

from app.models.catalog import Brand, Product, ProductCategory, Supplier
from app.models.orders import Order, OrderItem
from app.models.returns import RETURN_STATUSES, ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import (
    AnalyticsFilterParams,
    FilterOptionItem,
    FilterOptionsResponse,
)


def apply_order_filters(stmt: Select[Any], filters: AnalyticsFilterParams) -> Select[Any]:
    """Filter an Order/OrderItem/Product joined query using applicable global filters."""
    if filters.start_dt is not None:
        stmt = stmt.where(Order.order_date >= filters.start_dt)
    if filters.end_dt is not None:
        stmt = stmt.where(Order.order_date <= filters.end_dt)
    if filters.customer_id is not None:
        stmt = stmt.where(Order.customer_id == filters.customer_id)
    if filters.sales_channel:
        stmt = stmt.where(Order.sales_channel == filters.sales_channel)
    if filters.product_id is not None:
        stmt = stmt.where(OrderItem.product_id == filters.product_id)
    if filters.category_id is not None:
        stmt = stmt.where(Product.category_id == filters.category_id)
    if filters.brand_id is not None:
        stmt = stmt.where(Product.brand_id == filters.brand_id)
    if filters.supplier_id is not None:
        stmt = stmt.where(Product.supplier_id == filters.supplier_id)
    return stmt


def apply_return_filters(stmt: Select[Any], filters: AnalyticsFilterParams) -> Select[Any]:
    """Filter a ReturnRequest/ReturnItem/Product/Order/Reason joined query."""
    if filters.start_dt is not None:
        stmt = stmt.where(ReturnRequest.requested_at >= filters.start_dt)
    if filters.end_dt is not None:
        stmt = stmt.where(ReturnRequest.requested_at <= filters.end_dt)
    if filters.customer_id is not None:
        stmt = stmt.where(ReturnRequest.customer_id == filters.customer_id)
    if filters.status:
        stmt = stmt.where(ReturnRequest.status == filters.status)
    if filters.sales_channel:
        stmt = stmt.where(Order.sales_channel == filters.sales_channel)
    if filters.product_id is not None:
        stmt = stmt.where(ReturnItem.product_id == filters.product_id)
    if filters.category_id is not None:
        stmt = stmt.where(Product.category_id == filters.category_id)
    if filters.brand_id is not None:
        stmt = stmt.where(Product.brand_id == filters.brand_id)
    if filters.supplier_id is not None:
        stmt = stmt.where(Product.supplier_id == filters.supplier_id)
    if filters.reason_code:
        stmt = stmt.where(ReturnReason.code == filters.reason_code)
    return stmt


def get_filter_options(db: Session) -> FilterOptionsResponse:
    """Return live filter dropdown options populated from PostgreSQL tables."""
    categories = [
        FilterOptionItem(value=str(c.id), label=c.name)
        for c in db.scalars(select(ProductCategory).order_by(ProductCategory.name)).all()
    ]
    brands = [
        FilterOptionItem(value=str(b.id), label=b.name)
        for b in db.scalars(select(Brand).order_by(Brand.name)).all()
    ]
    suppliers = [
        FilterOptionItem(value=str(s.id), label=s.name)
        for s in db.scalars(select(Supplier).order_by(Supplier.name)).all()
    ]
    products = [
        FilterOptionItem(value=str(p.id), label=f"{p.sku} · {p.name}")
        for p in db.scalars(select(Product).order_by(Product.name)).all()
    ]
    reasons = [
        FilterOptionItem(value=r.code, label=r.name)
        for r in db.scalars(select(ReturnReason).order_by(ReturnReason.name)).all()
    ]
    channels = [
        ch
        for ch in db.scalars(
            select(distinct(Order.sales_channel)).order_by(Order.sales_channel)
        ).all()
        if ch
    ]
    return FilterOptionsResponse(
        categories=categories,
        brands=brands,
        suppliers=suppliers,
        products=products,
        statuses=list(RETURN_STATUSES),
        reasons=reasons,
        channels=channels,
    )
