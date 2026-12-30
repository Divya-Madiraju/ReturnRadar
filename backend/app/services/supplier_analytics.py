"""Module 5: Supplier quality, batch defect analysis, scorecards, and vendor trends."""

import uuid
from collections import defaultdict
from datetime import UTC
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError
from app.models.catalog import Product, Supplier
from app.models.operations import ProductDefect
from app.models.orders import Order, OrderItem
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_order_filters, apply_return_filters


def compute_supplier_analytics(
    db: Session, filters: AnalyticsFilterParams | None = None
) -> dict[str, Any]:
    """Compute supplier return rates, defect density, batch risks, and performance scorecards."""
    f = filters or AnalyticsFilterParams()
    suppliers = {s.id: s for s in db.scalars(select(Supplier)).all()}

    order_stmt = (
        select(Product.supplier_id, OrderItem.quantity, OrderItem.line_total)
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
    )
    order_stmt = apply_order_filters(order_stmt, f)
    sold_by_sup: dict[uuid.UUID, int] = defaultdict(int)
    rev_by_sup: dict[uuid.UUID, float] = defaultdict(float)
    for row in db.execute(order_stmt).all():
        sold_by_sup[row.supplier_id] += int(row.quantity)
        rev_by_sup[row.supplier_id] += float(row.line_total)

    ret_stmt = (
        select(
            Product.supplier_id,
            Product.sku,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            ReturnItem.batch_code,
            ReturnRequest.requested_at,
            ReturnReason.name.label("reason_name"),
            ReturnReason.category_group,
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    ret_stmt = apply_return_filters(ret_stmt, f)
    ret_rows = db.execute(ret_stmt).all()

    ret_by_sup: dict[uuid.UUID, int] = defaultdict(int)
    ret_val_by_sup: dict[uuid.UUID, float] = defaultdict(float)
    sup_reasons: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    sup_monthly: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    batch_stats: dict[tuple[uuid.UUID, str], dict[str, Any]] = {}

    for row in ret_rows:
        sid = row.supplier_id
        q = int(row.quantity)
        ret_by_sup[sid] += q
        ret_val_by_sup[sid] += float(row.unit_price) * q
        sup_reasons[sid][row.reason_name] += q

        rdt = row.requested_at if row.requested_at.tzinfo else row.requested_at.replace(tzinfo=UTC)
        sup_monthly[sid][rdt.strftime("%Y-%m")] += q

        b_code = row.batch_code or "UNSPECIFIED"
        b_entry = batch_stats.setdefault(
            (sid, b_code),
            {
                "supplier_id": str(sid),
                "supplier_name": suppliers[sid].name if sid in suppliers else "Unknown",
                "batch_code": b_code,
                "returned_units": 0,
                "quality_issues": 0,
                "skus": set(),
            },
        )
        b_entry["returned_units"] += q
        if row.category_group in {"quality", "fulfillment_damage"}:
            b_entry["quality_issues"] += q
        b_entry["skus"].add(row.sku)

    defects_by_sup: dict[uuid.UUID, int] = defaultdict(int)
    defects_by_batch: dict[tuple[uuid.UUID, str], int] = defaultdict(int)
    for d in db.scalars(select(ProductDefect)).all():
        defects_by_sup[d.supplier_id] += 1
        defects_by_batch[(d.supplier_id, d.batch_code or "UNSPECIFIED")] += 1

    scorecards: list[dict[str, Any]] = []
    for sid, sup in suppliers.items():
        sold = sold_by_sup.get(sid, 0)
        ret = ret_by_sup.get(sid, 0)
        if sold == 0 and ret == 0 and f.supplier_id != sid:
            continue
        ret_rate = round((ret / sold * 100.0) if sold > 0 else 0.0, 2)
        defect_cnt = defects_by_sup.get(sid, 0)
        defect_rate = round((defect_cnt / sold * 100.0) if sold > 0 else 0.0, 2)

        # Performance score penalizes elevated return rate and defect density
        computed_score = round(
            max(
                10.0,
                min(100.0, float(sup.reliability_score) - ret_rate * 0.9 - defect_rate * 2.2),
            ),
            1,
        )
        reasons_map = sup_reasons.get(sid, {})
        top_reason = max(reasons_map.items(), key=lambda kv: kv[1])[0] if reasons_map else "None"

        if ret_rate >= 22.0 or defect_cnt >= 6:
            status_tier = "critical_review"
            recommendation = (
                f"Audit {sup.name} manufacturing batches and tighten pre-shipment QC sampling."
            )
        elif ret_rate >= 14.0 or defect_cnt >= 3:
            status_tier = "watch"
            recommendation = (
                f"Review recurring '{top_reason}' complaints with {sup.name} account team."
            )
        else:
            status_tier = "healthy"
            recommendation = "Maintain current supplier SLA and periodic spot checks."

        scorecards.append(
            {
                "supplier_id": str(sid),
                "code": sup.code,
                "name": sup.name,
                "region": sup.region,
                "lead_time_days": sup.lead_time_days,
                "sold_units": sold,
                "returned_units": ret,
                "return_rate_pct": ret_rate,
                "defect_count": defect_cnt,
                "defect_rate_pct": defect_rate,
                "returned_value": round(ret_val_by_sup.get(sid, 0.0), 2),
                "performance_score": computed_score,
                "status_tier": status_tier,
                "top_return_reason": top_reason,
                "reasons_breakdown": [
                    {"reason": k, "count": v}
                    for k, v in sorted(reasons_map.items(), key=lambda kv: kv[1], reverse=True)
                ],
                "monthly_trend": [
                    {"month": m, "returns": c} for m, c in sorted(sup_monthly.get(sid, {}).items())
                ],
                "recommendation": recommendation,
            }
        )

    scorecards.sort(key=lambda x: x["performance_score"])

    batches = []
    for (sid, b_code), b_data in batch_stats.items():
        d_cnt = defects_by_batch.get((sid, b_code), 0)
        batches.append(
            {
                "supplier_id": b_data["supplier_id"],
                "supplier_name": b_data["supplier_name"],
                "batch_code": b_code,
                "returned_units": b_data["returned_units"],
                "quality_issues": b_data["quality_issues"],
                "defect_count": d_cnt,
                "affected_skus": sorted(b_data["skus"]),
            }
        )
    batches.sort(key=lambda x: (x["defect_count"], x["returned_units"]), reverse=True)

    return {
        "suppliers": scorecards,
        "batch_analysis": batches[:20],
        "flagged_suppliers": [s for s in scorecards if s["status_tier"] != "healthy"],
    }


def get_supplier_detail(db: Session, supplier_id: uuid.UUID) -> dict[str, Any]:
    if db.get(Supplier, supplier_id) is None:
        raise DomainNotFoundError("Supplier not found")
    res = compute_supplier_analytics(db, AnalyticsFilterParams(supplier_id=supplier_id))
    return {
        "supplier": res["suppliers"][0] if res["suppliers"] else None,
        "batches": res["batch_analysis"],
    }
