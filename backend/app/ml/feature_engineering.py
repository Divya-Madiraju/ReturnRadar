"""Leak-free temporal feature engineering for return probability prediction (Module 8)."""

import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Product, ProductCategory, Supplier
from app.models.operations import ProductDefect
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import ReturnItem, ReturnRequest

NUMERIC_FEATURES: list[str] = [
    "unit_price",
    "order_quantity",
    "discount_ratio",
    "delivery_duration_days",
    "product_rating",
    "description_accuracy_score",
    "has_sizing_chart",
    "supplier_reliability_score",
    "customer_account_age_days",
    "customer_prior_orders",
    "customer_prior_return_rate",
    "product_prior_orders",
    "product_prior_return_rate",
    "product_prior_defect_rate",
    "category_prior_return_rate",
    "shipping_cost",
]

CATEGORICAL_FEATURES: list[str] = [
    "category",
    "sales_channel",
    "shipping_carrier",
    "customer_segment",
    "payment_method",
]


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def build_order_item_feature_frame(db: Session) -> pd.DataFrame:
    """Build chronologically ordered, leak-free feature DataFrame from PostgreSQL history."""
    rows = db.execute(
        select(
            OrderItem.id.label("order_item_id"),
            OrderItem.order_id,
            OrderItem.product_id,
            OrderItem.quantity,
            OrderItem.unit_price,
            OrderItem.discount_amount,
            Order.customer_id,
            Order.order_date,
            Order.delivery_duration_days,
            Order.sales_channel,
            Order.shipping_carrier,
            Order.shipping_cost,
            Order.payment_method,
            Product.average_rating,
            Product.description_accuracy_score,
            Product.has_sizing_chart,
            Product.category_id,
            ProductCategory.name.label("category_name"),
            Supplier.reliability_score.label("supplier_reliability"),
            Customer.segment.label("customer_segment"),
            Customer.account_age_days.label("customer_age_days"),
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .join(Supplier, Product.supplier_id == Supplier.id)
        .join(Customer, Order.customer_id == Customer.id)
        .order_by(Order.order_date.asc(), OrderItem.id.asc())
    ).all()

    returned_oi_ids: set[uuid.UUID] = set()
    for ri in db.execute(
        select(ReturnItem.order_item_id)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .where(ReturnRequest.status != "Rejected")
    ).all():
        returned_oi_ids.add(ri.order_item_id)

    defect_dates: dict[uuid.UUID, list[datetime]] = defaultdict(list)
    for d in db.scalars(select(ProductDefect)).all():
        defect_dates[d.product_id].append(_utc(d.created_at))

    cust_seen: dict[uuid.UUID, int] = defaultdict(int)
    cust_ret: dict[uuid.UUID, int] = defaultdict(int)
    prod_seen: dict[uuid.UUID, int] = defaultdict(int)
    prod_ret: dict[uuid.UUID, int] = defaultdict(int)
    cat_seen: dict[uuid.UUID, int] = defaultdict(int)
    cat_ret: dict[uuid.UUID, int] = defaultdict(int)

    records: list[dict[str, Any]] = []
    for r in rows:
        ord_dt = _utc(r.order_date)
        c_seen = cust_seen[r.customer_id]
        c_ret = cust_ret[r.customer_id]
        p_seen = prod_seen[r.product_id]
        p_ret = prod_ret[r.product_id]
        k_seen = cat_seen[r.category_id]
        k_ret = cat_ret[r.category_id]

        prior_defects = sum(1 for dt in defect_dates.get(r.product_id, []) if dt < ord_dt)
        unit_p = float(r.unit_price)
        qty = int(r.quantity)
        gross = max(1e-6, unit_p * qty)

        is_ret = 1 if r.order_item_id in returned_oi_ids else 0
        records.append(
            {
                "order_item_id": str(r.order_item_id),
                "order_id": str(r.order_id),
                "product_id": str(r.product_id),
                "order_date": ord_dt,
                "unit_price": unit_p,
                "order_quantity": qty,
                "discount_ratio": round(float(r.discount_amount) / gross, 4),
                "delivery_duration_days": float(r.delivery_duration_days or 3),
                "product_rating": float(r.average_rating),
                "description_accuracy_score": float(r.description_accuracy_score),
                "has_sizing_chart": 1.0 if r.has_sizing_chart else 0.0,
                "supplier_reliability_score": float(r.supplier_reliability),
                "customer_account_age_days": float(r.customer_age_days),
                "customer_prior_orders": float(c_seen),
                "customer_prior_return_rate": round(c_ret / c_seen, 4) if c_seen > 0 else 0.12,
                "product_prior_orders": float(p_seen),
                "product_prior_return_rate": round(p_ret / p_seen, 4) if p_seen > 0 else 0.12,
                "product_prior_defect_rate": (
                    round(prior_defects / p_seen, 4) if p_seen > 0 else 0.02
                ),
                "category_prior_return_rate": round(k_ret / k_seen, 4) if k_seen > 0 else 0.12,
                "shipping_cost": float(r.shipping_cost),
                "category": r.category_name,
                "sales_channel": r.sales_channel,
                "shipping_carrier": r.shipping_carrier,
                "customer_segment": r.customer_segment,
                "payment_method": r.payment_method,
                "is_returned": is_ret,
            }
        )

        # Update historical counters strictly AFTER recording features for this row
        cust_seen[r.customer_id] += 1
        prod_seen[r.product_id] += 1
        cat_seen[r.category_id] += 1
        if is_ret:
            cust_ret[r.customer_id] += 1
            prod_ret[r.product_id] += 1
            cat_ret[r.category_id] += 1

    return pd.DataFrame(records)


def build_live_inference_features(
    db: Session,
    *,
    product_id: uuid.UUID,
    customer_id: uuid.UUID | None = None,
    order_quantity: int = 1,
    delivery_duration_days: int = 3,
    discount_ratio: float = 0.0,
    shipping_cost: float = 7.5,
    sales_channel: str = "web_store",
    shipping_carrier: str = "FastShip",
    payment_method: str = "card",
) -> dict[str, Any]:
    """Assemble feature dictionary for live single-order/SKU return probability scoring."""
    prod = db.get(Product, product_id)
    if prod is None:
        raise ValueError("Product not found for ML feature extraction")
    cat = db.get(ProductCategory, prod.category_id)
    sup = db.get(Supplier, prod.supplier_id)
    cust = db.get(Customer, customer_id) if customer_id else None

    p_orders = int(
        db.scalar(select(func.count(OrderItem.id)).where(OrderItem.product_id == prod.id)) or 0
    )
    p_rets = int(
        db.scalar(select(func.count(ReturnItem.id)).where(ReturnItem.product_id == prod.id)) or 0
    )
    p_defects = int(
        db.scalar(select(func.count(ProductDefect.id)).where(ProductDefect.product_id == prod.id))
        or 0
    )

    k_orders = int(
        db.scalar(
            select(func.count(OrderItem.id))
            .join(Product, OrderItem.product_id == Product.id)
            .where(Product.category_id == prod.category_id)
        )
        or 0
    )
    k_rets = int(
        db.scalar(
            select(func.count(ReturnItem.id))
            .join(Product, ReturnItem.product_id == Product.id)
            .where(Product.category_id == prod.category_id)
        )
        or 0
    )

    c_orders = 0
    c_rets = 0
    if cust is not None:
        c_orders = int(
            db.scalar(select(func.count(Order.id)).where(Order.customer_id == cust.id)) or 0
        )
        c_rets = int(
            db.scalar(
                select(func.count(ReturnRequest.id)).where(ReturnRequest.customer_id == cust.id)
            )
            or 0
        )

    return {
        "unit_price": float(prod.unit_price),
        "order_quantity": float(order_quantity),
        "discount_ratio": float(discount_ratio),
        "delivery_duration_days": float(delivery_duration_days),
        "product_rating": float(prod.average_rating),
        "description_accuracy_score": float(prod.description_accuracy_score),
        "has_sizing_chart": 1.0 if prod.has_sizing_chart else 0.0,
        "supplier_reliability_score": float(sup.reliability_score if sup else 90.0),
        "customer_account_age_days": float(cust.account_age_days if cust else 120),
        "customer_prior_orders": float(c_orders),
        "customer_prior_return_rate": round(c_rets / c_orders, 4) if c_orders > 0 else 0.12,
        "product_prior_orders": float(p_orders),
        "product_prior_return_rate": round(p_rets / p_orders, 4) if p_orders > 0 else 0.12,
        "product_prior_defect_rate": round(p_defects / p_orders, 4) if p_orders > 0 else 0.02,
        "category_prior_return_rate": round(k_rets / k_orders, 4) if k_orders > 0 else 0.12,
        "shipping_cost": float(shipping_cost),
        "category": cat.name if cat else "Apparel",
        "sales_channel": sales_channel,
        "shipping_carrier": shipping_carrier,
        "customer_segment": cust.segment if cust else "regular",
        "payment_method": payment_method,
    }
