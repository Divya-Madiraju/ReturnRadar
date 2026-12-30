"""Module 6: Financial return intelligence separating gross refunds, recovery, and net impact."""

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Product, ProductCategory
from app.models.operations import ProductInspection, ReturnShipment
from app.models.orders import Order, OrderItem
from app.models.returns import Refund, Replacement, ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_order_filters, apply_return_filters


def compute_financial_analytics(
    db: Session, filters: AnalyticsFilterParams | None = None
) -> dict[str, Any]:
    """Compute economic impact separating refunds, recovery, shipping, processing, and net loss."""
    f = filters or AnalyticsFilterParams()

    ord_stmt = (
        select(
            func.coalesce(func.sum(OrderItem.line_total), 0).label("gross_revenue"),
            func.coalesce(func.sum(OrderItem.quantity * Product.unit_cost), 0).label("cogs"),
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
    )
    ord_stmt = apply_order_filters(ord_stmt, f)
    ord_row = db.execute(ord_stmt).one()
    gross_revenue = float(ord_row.gross_revenue or 0.0)
    cogs = float(ord_row.cogs or 0.0)
    gross_margin = max(0.0, gross_revenue - cogs)

    ret_stmt = (
        select(
            ReturnRequest.id.label("ret_id"),
            ReturnRequest.requested_at,
            ReturnItem.id.label("item_id"),
            ReturnItem.product_id,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            ReturnItem.recovery_value,
            ReturnItem.processing_cost,
            Product.sku,
            Product.name.label("product_name"),
            ProductCategory.name.label("category_name"),
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    ret_stmt = apply_return_filters(ret_stmt, f)
    ret_rows = db.execute(ret_stmt).all()

    matched_ret_ids = {r.ret_id for r in ret_rows}
    matched_item_ids = {r.item_id for r in ret_rows}

    insp_by_item: dict[Any, ProductInspection] = {}
    if matched_item_ids:
        for insp in db.scalars(
            select(ProductInspection)
            .where(ProductInspection.return_item_id.in_(matched_item_ids))
            .order_by(ProductInspection.inspected_at.asc())
        ).all():
            insp_by_item[insp.return_item_id] = insp

    total_returned_value = 0.0
    recoverable_value = 0.0
    item_proc_cost = 0.0
    disposition_totals: dict[str, float] = defaultdict(float)
    cat_fin: dict[str, dict[str, float]] = defaultdict(
        lambda: {"returned_value": 0.0, "recovery": 0.0, "processing": 0.0}
    )
    prod_fin: dict[str, dict[str, Any]] = {}

    for row in ret_rows:
        qty = int(row.quantity)
        val = float(row.unit_price) * qty
        insp_rec = insp_by_item.get(row.item_id)
        rec = (
            float(insp_rec.recovery_estimate)
            if insp_rec is not None
            else float(row.recovery_value)
        )
        proc = float(row.processing_cost)
        if insp_rec is not None:
            disposition_totals[insp_rec.qc_decision] += rec
        else:
            disposition_totals["estimated_uninspected"] += rec

        total_returned_value += val
        recoverable_value += rec
        item_proc_cost += proc

        cat_fin[row.category_name]["returned_value"] += val
        cat_fin[row.category_name]["recovery"] += rec
        cat_fin[row.category_name]["processing"] += proc

        p_entry = prod_fin.setdefault(
            row.sku,
            {
                "sku": row.sku,
                "product_name": row.product_name,
                "category": row.category_name,
                "returned_units": 0,
                "returned_value": 0.0,
                "recovery_value": 0.0,
                "processing_cost": 0.0,
            },
        )
        p_entry["returned_units"] += qty
        p_entry["returned_value"] += val
        p_entry["recovery_value"] += rec
        p_entry["processing_cost"] += proc

    refund_expenditure = 0.0
    restocking_fees = 0.0
    refund_proc_cost = 0.0
    if matched_ret_ids:
        for rfd in db.scalars(
            select(Refund).where(Refund.return_request_id.in_(matched_ret_ids))
        ).all():
            refund_expenditure += float(rfd.amount)
            restocking_fees += float(rfd.restocking_fee)
            refund_proc_cost += float(rfd.processing_cost)

    replacement_cost = 0.0
    if matched_ret_ids:
        for rep in db.scalars(
            select(Replacement).where(Replacement.return_request_id.in_(matched_ret_ids))
        ).all():
            replacement_cost += float(rep.fulfillment_cost)

    shipping_expenses = 0.0
    reverse_logistics_cost = 0.0
    if matched_ret_ids:
        for ship in db.scalars(
            select(ReturnShipment).where(
                ReturnShipment.return_request_id.in_(matched_ret_ids)
            )
        ).all():
            shipping_expenses += float(ship.shipping_cost)
            reverse_logistics_cost += float(ship.reverse_logistics_cost)

    processing_expenses = max(item_proc_cost, refund_proc_cost)
    gross_outflow = (
        refund_expenditure
        + replacement_cost
        + shipping_expenses
        + reverse_logistics_cost
        + processing_expenses
    )
    # If refunds haven't been disbursed yet for open returns, expose pending exposure separately
    pending_refund_exposure = max(0.0, total_returned_value - refund_expenditure)
    net_economic_impact = max(
        0.0,
        (
            total_returned_value
            + replacement_cost
            + shipping_expenses
            + reverse_logistics_cost
            + processing_expenses
            - recoverable_value
            - restocking_fees
        ),
    )

    recovery_rate_pct = round(
        (recoverable_value / total_returned_value * 100.0) if total_returned_value > 0 else 0.0,
        2,
    )
    margin_erosion_pct = round(
        (net_economic_impact / gross_margin * 100.0) if gross_margin > 0 else 0.0, 2
    )

    category_breakdown = []
    for cat, vals in sorted(
        cat_fin.items(), key=lambda kv: kv[1]["returned_value"], reverse=True
    ):
        net_c = max(0.0, vals["returned_value"] + vals["processing"] - vals["recovery"])
        category_breakdown.append(
            {
                "category": cat,
                "returned_value": round(vals["returned_value"], 2),
                "recoverable_value": round(vals["recovery"], 2),
                "processing_cost": round(vals["processing"], 2),
                "net_impact": round(net_c, 2),
            }
        )

    product_breakdown = []
    for p in prod_fin.values():
        net_p = max(0.0, p["returned_value"] + p["processing_cost"] - p["recovery_value"])
        product_breakdown.append(
            {
                "sku": p["sku"],
                "product_name": p["product_name"],
                "category": p["category"],
                "returned_units": p["returned_units"],
                "returned_value": round(p["returned_value"], 2),
                "recoverable_value": round(p["recovery_value"], 2),
                "processing_cost": round(p["processing_cost"], 2),
                "net_impact": round(net_p, 2),
            }
        )
    product_breakdown.sort(key=lambda x: x["net_impact"], reverse=True)

    return {
        "summary": {
            "gross_revenue": round(gross_revenue, 2),
            "gross_margin": round(gross_margin, 2),
            "total_returned_product_value": round(total_returned_value, 2),
            "refund_expenditure": round(refund_expenditure, 2),
            "pending_refund_exposure": round(pending_refund_exposure, 2),
            "restocking_fees_recovered": round(restocking_fees, 2),
            "replacement_costs": round(replacement_cost, 2),
            "return_shipping_expenses": round(shipping_expenses, 2),
            "reverse_logistics_costs": round(reverse_logistics_cost, 2),
            "return_processing_costs": round(processing_expenses, 2),
            "recoverable_inventory_value": round(recoverable_value, 2),
            "gross_cash_outflow": round(gross_outflow, 2),
            "net_economic_impact": round(net_economic_impact, 2),
            "inventory_recovery_rate_pct": recovery_rate_pct,
            "margin_erosion_pct": margin_erosion_pct,
        },
        "category_breakdown": category_breakdown,
        "product_breakdown": product_breakdown[:20],
        "recovery_by_disposition": {k: round(v, 2) for k, v in sorted(disposition_totals.items())},
    }


def _fin_bucket(dt: datetime, period: str) -> str:
    u = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    if period == "daily":
        return u.strftime("%Y-%m-%d")
    if period == "weekly":
        iso = u.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return u.strftime("%Y-%m")


def compute_financial_timeseries(
    db: Session,
    *,
    filters: AnalyticsFilterParams | None = None,
    period: str = "monthly",
) -> list[dict[str, Any]]:
    """Build daily, weekly, or monthly financial impact summaries and cost trends."""
    f = filters or AnalyticsFilterParams()

    ord_stmt = (
        select(Order.order_date, OrderItem.line_total)
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
    )
    ord_stmt = apply_order_filters(ord_stmt, f)
    rev_by_period: dict[str, float] = defaultdict(float)
    for r in db.execute(ord_stmt).all():
        rev_by_period[_fin_bucket(r.order_date, period)] += float(r.line_total)

    ret_stmt = (
        select(
            ReturnRequest.id.label("ret_id"),
            ReturnRequest.requested_at,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            ReturnItem.recovery_value,
            ReturnItem.processing_cost,
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    ret_stmt = apply_return_filters(ret_stmt, f)
    ret_rows = db.execute(ret_stmt).all()

    ret_period_map: dict[Any, str] = {}
    ret_val_p: dict[str, float] = defaultdict(float)
    rec_val_p: dict[str, float] = defaultdict(float)
    proc_p: dict[str, float] = defaultdict(float)
    for r in ret_rows:
        b = _fin_bucket(r.requested_at, period)
        ret_period_map[r.ret_id] = b
        ret_val_p[b] += float(r.unit_price) * int(r.quantity)
        rec_val_p[b] += float(r.recovery_value)
        proc_p[b] += float(r.processing_cost)

    refund_p: dict[str, float] = defaultdict(float)
    ship_p: dict[str, float] = defaultdict(float)
    if ret_period_map:
        ids = set(ret_period_map.keys())
        for rfd in db.scalars(select(Refund).where(Refund.return_request_id.in_(ids))).all():
            refund_p[ret_period_map[rfd.return_request_id]] += float(rfd.amount)
        for shp in db.scalars(
            select(ReturnShipment).where(ReturnShipment.return_request_id.in_(ids))
        ).all():
            ship_p[ret_period_map[shp.return_request_id]] += float(shp.shipping_cost) + float(
                shp.reverse_logistics_cost
            )

    all_buckets = sorted(set(rev_by_period.keys()) | set(ret_val_p.keys()))
    rows_out: list[dict[str, Any]] = []
    for b in all_buckets:
        rev = round(rev_by_period.get(b, 0.0), 2)
        ret_v = round(ret_val_p.get(b, 0.0), 2)
        rec_v = round(rec_val_p.get(b, 0.0), 2)
        cost_v = round(proc_p.get(b, 0.0) + ship_p.get(b, 0.0), 2)
        rfd_v = round(refund_p.get(b, 0.0), 2)
        net_v = round(max(0.0, ret_v + cost_v - rec_v), 2)
        rows_out.append(
            {
                "period": b,
                "gross_revenue": rev,
                "returned_value": ret_v,
                "refund_expenditure": rfd_v,
                "recoverable_value": rec_v,
                "shipping_and_processing_cost": cost_v,
                "net_economic_impact": net_v,
                "net_impact_pct_of_revenue": round((net_v / rev * 100.0) if rev > 0 else 0.0, 2),
            }
        )
    return rows_out
