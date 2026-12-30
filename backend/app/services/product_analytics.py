"""Module 3: Product return intelligence, leaderboards, profitability, and SKU drilldowns."""

import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError
from app.models.catalog import Brand, Product, ProductCategory, Supplier
from app.models.operations import ProductDefect
from app.models.orders import Order, OrderItem
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_order_filters, apply_return_filters


def compute_product_analytics(
    db: Session, filters: AnalyticsFilterParams | None = None
) -> dict[str, Any]:
    """Compute SKU-level return rates, leaderboards, brand/category splits, and profitability."""
    f = filters or AnalyticsFilterParams()

    order_stmt = (
        select(
            OrderItem.product_id,
            OrderItem.quantity,
            OrderItem.line_total,
            Order.order_date,
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
    )
    order_stmt = apply_order_filters(order_stmt, f)
    order_rows = db.execute(order_stmt).all()

    ret_stmt = (
        select(
            ReturnItem.product_id,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            ReturnItem.recovery_value,
            ReturnItem.processing_cost,
            ReturnRequest.requested_at,
            ReturnReason.category_group,
            ReturnReason.name.label("reason_name"),
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    ret_stmt = apply_return_filters(ret_stmt, f)
    ret_rows = db.execute(ret_stmt).all()

    defect_counts: dict[uuid.UUID, int] = defaultdict(int)
    for d in db.scalars(select(ProductDefect)).all():
        defect_counts[d.product_id] += 1

    # Load product catalog metadata
    meta_rows = db.execute(
        select(
            Product.id,
            Product.sku,
            Product.name,
            Product.unit_price,
            Product.unit_cost,
            Product.average_rating,
            Product.batch_code,
            ProductCategory.name.label("category_name"),
            Brand.name.label("brand_name"),
            Supplier.name.label("supplier_name"),
        )
        .select_from(Product)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .join(Brand, Product.brand_id == Brand.id)
        .join(Supplier, Product.supplier_id == Supplier.id)
    ).all()
    meta_by_id = {m.id: m for m in meta_rows}

    now = datetime.now(UTC)
    recent_cut = now - timedelta(days=30)
    prior_cut = now - timedelta(days=60)

    sold_qty: dict[uuid.UUID, int] = defaultdict(int)
    gross_rev: dict[uuid.UUID, float] = defaultdict(float)
    recent_sold: dict[uuid.UUID, int] = defaultdict(int)
    prior_sold: dict[uuid.UUID, int] = defaultdict(int)

    for row in order_rows:
        pid = row.product_id
        q = int(row.quantity)
        sold_qty[pid] += q
        gross_rev[pid] += float(row.line_total)
        odt = row.order_date if row.order_date.tzinfo else row.order_date.replace(tzinfo=UTC)
        if odt >= recent_cut:
            recent_sold[pid] += q
        elif odt >= prior_cut:
            prior_sold[pid] += q

    ret_qty: dict[uuid.UUID, int] = defaultdict(int)
    ret_value: dict[uuid.UUID, float] = defaultdict(float)
    rec_value: dict[uuid.UUID, float] = defaultdict(float)
    proc_cost: dict[uuid.UUID, float] = defaultdict(float)
    quality_ret_qty: dict[uuid.UUID, int] = defaultdict(int)
    recent_ret: dict[uuid.UUID, int] = defaultdict(int)
    prior_ret: dict[uuid.UUID, int] = defaultdict(int)
    prod_reasons: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for row in ret_rows:
        pid = row.product_id
        q = int(row.quantity)
        ret_qty[pid] += q
        ret_value[pid] += float(row.unit_price) * q
        rec_value[pid] += float(row.recovery_value)
        proc_cost[pid] += float(row.processing_cost)
        prod_reasons[pid][row.reason_name] += q
        if row.category_group in {"quality", "fulfillment_damage"}:
            quality_ret_qty[pid] += q
        rdt = row.requested_at if row.requested_at.tzinfo else row.requested_at.replace(tzinfo=UTC)
        if rdt >= recent_cut:
            recent_ret[pid] += q
        elif rdt >= prior_cut:
            prior_ret[pid] += q

    products_summary: list[dict[str, Any]] = []
    cat_agg: dict[str, dict[str, float]] = defaultdict(
        lambda: {"sold": 0.0, "returned": 0.0, "refund_val": 0.0}
    )
    brand_agg: dict[str, dict[str, float]] = defaultdict(
        lambda: {"sold": 0.0, "returned": 0.0, "refund_val": 0.0}
    )

    for pid, meta in meta_by_id.items():
        s_q = sold_qty.get(pid, 0)
        r_q = ret_qty.get(pid, 0)
        if s_q == 0 and r_q == 0:
            continue
        rate = round((r_q / s_q * 100.0) if s_q > 0 else 0.0, 2)
        rev = round(gross_rev.get(pid, 0.0), 2)
        cogs = round(float(meta.unit_cost) * s_q, 2)
        r_val = round(ret_value.get(pid, 0.0), 2)
        net_return_loss = round(
            max(0.0, r_val + proc_cost.get(pid, 0.0) - rec_value.get(pid, 0.0)), 2
        )
        net_profit = round(rev - cogs - net_return_loss, 2)

        rec_rate = (
            (recent_ret.get(pid, 0) / recent_sold.get(pid, 0) * 100.0)
            if recent_sold.get(pid, 0) > 0
            else 0.0
        )
        pri_rate = (
            (prior_ret.get(pid, 0) / prior_sold.get(pid, 0) * 100.0)
            if prior_sold.get(pid, 0) > 0
            else 0.0
        )
        trend_delta = round(rec_rate - pri_rate, 2)

        reasons_map = prod_reasons.get(pid, {})
        top_reason = max(reasons_map.items(), key=lambda kv: kv[1])[0] if reasons_map else "None"
        d_count = defect_counts.get(pid, 0)
        q_count = quality_ret_qty.get(pid, 0)

        needs_investigation = rate >= 20.0 or d_count >= 3 or trend_delta >= 10.0

        products_summary.append(
            {
                "product_id": str(pid),
                "sku": meta.sku,
                "name": meta.name,
                "category": meta.category_name,
                "brand": meta.brand_name,
                "supplier": meta.supplier_name,
                "batch_code": meta.batch_code,
                "unit_price": float(meta.unit_price),
                "average_rating": float(meta.average_rating),
                "sold_units": s_q,
                "returned_units": r_q,
                "return_rate_pct": rate,
                "return_trend_delta_pct": trend_delta,
                "gross_revenue": rev,
                "returned_value": r_val,
                "net_return_loss": net_return_loss,
                "net_profit": net_profit,
                "defect_count": d_count,
                "quality_return_units": q_count,
                "top_reason": top_reason,
                "needs_investigation": needs_investigation,
            }
        )

        cat_agg[meta.category_name]["sold"] += s_q
        cat_agg[meta.category_name]["returned"] += r_q
        cat_agg[meta.category_name]["refund_val"] += r_val

        brand_agg[meta.brand_name]["sold"] += s_q
        brand_agg[meta.brand_name]["returned"] += r_q
        brand_agg[meta.brand_name]["refund_val"] += r_val

    highest = sorted(
        products_summary, key=lambda x: (x["return_rate_pct"], x["returned_units"]), reverse=True
    )[:10]
    lowest = sorted(
        [p for p in products_summary if p["sold_units"] >= 3],
        key=lambda x: (x["return_rate_pct"], -x["sold_units"]),
    )[:10]
    rising = sorted(
        [p for p in products_summary if p["return_trend_delta_pct"] > 0],
        key=lambda x: x["return_trend_delta_pct"],
        reverse=True,
    )[:8]
    recurring_defects = sorted(
        [p for p in products_summary if p["defect_count"] > 0 or p["quality_return_units"] >= 2],
        key=lambda x: (x["defect_count"], x["quality_return_units"]),
        reverse=True,
    )[:10]

    category_comparisons = [
        {
            "category": cat,
            "sold_units": int(vals["sold"]),
            "returned_units": int(vals["returned"]),
            "return_rate_pct": round(
                (vals["returned"] / vals["sold"] * 100.0) if vals["sold"] > 0 else 0.0, 2
            ),
            "returned_value": round(vals["refund_val"], 2),
        }
        for cat, vals in sorted(cat_agg.items(), key=lambda kv: kv[1]["returned"], reverse=True)
    ]

    brand_comparisons = [
        {
            "brand": br,
            "sold_units": int(vals["sold"]),
            "returned_units": int(vals["returned"]),
            "return_rate_pct": round(
                (vals["returned"] / vals["sold"] * 100.0) if vals["sold"] > 0 else 0.0, 2
            ),
            "returned_value": round(vals["refund_val"], 2),
        }
        for br, vals in sorted(brand_agg.items(), key=lambda kv: kv[1]["returned"], reverse=True)
    ]

    return {
        "products": sorted(products_summary, key=lambda x: x["return_rate_pct"], reverse=True),
        "highest_return_products": highest,
        "lowest_return_products": lowest,
        "rising_return_products": rising,
        "recurring_defect_products": recurring_defects,
        "investigation_candidates": [p for p in highest if p["needs_investigation"]],
        "category_comparisons": category_comparisons,
        "brand_comparisons": brand_comparisons,
    }


def get_product_drilldown(db: Session, product_id: uuid.UUID) -> dict[str, Any]:
    """Return SKU-level return history, reason breakdown, and defect records."""
    product = db.get(Product, product_id)
    if product is None:
        raise DomainNotFoundError("Product not found")

    analytics = compute_product_analytics(db, AnalyticsFilterParams(product_id=product_id))
    summary = (
        analytics["products"][0]
        if analytics["products"]
        else {
            "product_id": str(product.id),
            "sku": product.sku,
            "name": product.name,
            "sold_units": 0,
            "returned_units": 0,
            "return_rate_pct": 0.0,
        }
    )

    history_rows = db.execute(
        select(
            ReturnRequest.return_number,
            ReturnRequest.status,
            ReturnRequest.requested_at,
            ReturnItem.quantity,
            ReturnItem.condition_reported,
            ReturnReason.name.label("reason_name"),
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
        .where(ReturnItem.product_id == product_id)
        .order_by(ReturnRequest.requested_at.desc())
        .limit(25)
    ).all()

    return {
        "summary": summary,
        "return_history": [
            {
                "return_number": r.return_number,
                "status": r.status,
                "requested_at": r.requested_at.isoformat(),
                "quantity": r.quantity,
                "condition_reported": r.condition_reported,
                "reason": r.reason_name,
            }
            for r in history_rows
        ],
    }
