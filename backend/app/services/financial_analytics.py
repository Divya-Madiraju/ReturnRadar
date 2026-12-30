"""Module 6: Financial return intelligence separating gross refunds, recovery, and net impact."""

from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Product, ProductCategory
from app.models.operations import ReturnShipment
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

    total_returned_value = 0.0
    recoverable_value = 0.0
    item_proc_cost = 0.0
    cat_fin: dict[str, dict[str, float]] = defaultdict(
        lambda: {"returned_value": 0.0, "recovery": 0.0, "processing": 0.0}
    )
    prod_fin: dict[str, dict[str, Any]] = {}

    for row in ret_rows:
        qty = int(row.quantity)
        val = float(row.unit_price) * qty
        rec = float(row.recovery_value)
        proc = float(row.processing_cost)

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
    }
