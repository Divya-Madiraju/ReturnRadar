"""Module 2: Return reason analytics, category/product breakdown, trends, and recurring issues."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Product, ProductCategory
from app.models.orders import Order
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_return_filters


def compute_reason_analytics(
    db: Session, filters: AnalyticsFilterParams | None = None
) -> dict[str, Any]:
    """Compute reason distribution, category/product matrices, monthly trends, and surges."""
    f = filters or AnalyticsFilterParams()
    stmt = (
        select(
            ReturnRequest.requested_at,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            ReturnReason.code,
            ReturnReason.name,
            ReturnReason.category_group,
            ReturnReason.is_preventable,
            ReturnReason.owner_domain,
            Product.id.label("product_id"),
            Product.sku,
            Product.name.label("product_name"),
            ProductCategory.name.label("category_name"),
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
    )
    stmt = apply_return_filters(stmt, f)
    rows = db.execute(stmt).all()

    total_qty = sum(int(r.quantity) for r in rows)
    preventable_qty = sum(int(r.quantity) for r in rows if r.is_preventable)

    reason_counts: dict[str, dict[str, Any]] = {}
    cat_reason_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    prod_reason_counts: dict[tuple[str, str, str], int] = defaultdict(int)
    monthly_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    now = datetime.now(UTC)
    recent_cutoff = now - timedelta(days=30)
    prior_cutoff = now - timedelta(days=60)
    recent_by_reason: dict[str, int] = defaultdict(int)
    prior_by_reason: dict[str, int] = defaultdict(int)

    for r in rows:
        qty = int(r.quantity)
        val = float(r.unit_price) * qty
        entry = reason_counts.setdefault(
            r.code,
            {
                "reason_code": r.code,
                "reason_name": r.name,
                "category_group": r.category_group,
                "owner_domain": r.owner_domain,
                "is_preventable": bool(r.is_preventable),
                "count": 0,
                "returned_value": 0.0,
            },
        )
        entry["count"] += qty
        entry["returned_value"] = round(entry["returned_value"] + val, 2)

        cat_reason_counts[r.category_name][r.name] += qty
        prod_reason_counts[(r.sku, r.product_name, r.name)] += qty

        req_at = r.requested_at
        if req_at.tzinfo is None:
            req_at = req_at.replace(tzinfo=UTC)
        month_key = req_at.strftime("%Y-%m")
        monthly_counts[month_key][r.name] += qty

        if req_at >= recent_cutoff:
            recent_by_reason[r.code] += qty
        elif req_at >= prior_cutoff:
            prior_by_reason[r.code] += qty

    distribution = sorted(reason_counts.values(), key=lambda x: x["count"], reverse=True)
    for item in distribution:
        item["share_pct"] = round(
            (item["count"] / total_qty * 100.0) if total_qty > 0 else 0.0, 2
        )

    category_breakdown = []
    for cat_name, reasons_map in sorted(cat_reason_counts.items()):
        cat_total = sum(reasons_map.values())
        top_reason, top_count = max(reasons_map.items(), key=lambda kv: kv[1])
        category_breakdown.append(
            {
                "category": cat_name,
                "total_returned_units": cat_total,
                "top_reason": top_reason,
                "top_reason_count": top_count,
                "reasons": [
                    {"reason": k, "count": v}
                    for k, v in sorted(reasons_map.items(), key=lambda kv: kv[1], reverse=True)
                ],
            }
        )

    product_breakdown = [
        {
            "sku": sku,
            "product_name": pname,
            "reason": rname,
            "count": cnt,
        }
        for (sku, pname, rname), cnt in sorted(
            prod_reason_counts.items(), key=lambda kv: kv[1], reverse=True
        )[:15]
    ]

    monthly_trends = [
        {"month": m, "total": sum(rmap.values()), "by_reason": dict(rmap)}
        for m, rmap in sorted(monthly_counts.items())
    ]

    recurring_issues = []
    for item in distribution:
        code = item["reason_code"]
        rec_c = recent_by_reason.get(code, 0)
        pri_c = prior_by_reason.get(code, 0)
        growth = round(((rec_c - pri_c) / max(1, pri_c)) * 100.0, 1) if rec_c > 0 else 0.0
        if item["share_pct"] >= 10.0 or growth >= 25.0:
            recurring_issues.append(
                {
                    "reason_code": code,
                    "reason_name": item["reason_name"],
                    "owner_domain": item["owner_domain"],
                    "recent_30d_count": rec_c,
                    "prior_30d_count": pri_c,
                    "growth_pct": growth,
                    "share_pct": item["share_pct"],
                    "is_preventable": item["is_preventable"],
                }
            )

    return {
        "total_returned_units": total_qty,
        "preventable_units": preventable_qty,
        "preventable_share_pct": round(
            (preventable_qty / total_qty * 100.0) if total_qty > 0 else 0.0, 2
        ),
        "distribution": distribution,
        "category_breakdown": category_breakdown,
        "product_breakdown": product_breakdown,
        "monthly_trends": monthly_trends,
        "recurring_issues": recurring_issues,
    }
