"""Module 4: Customer return intelligence, segmentation, CLV impact, and explainable indicators."""

import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError
from app.core.rbac import apply_customer_pii_policy, get_role_permissions
from app.models.auth import User
from app.models.catalog import Product
from app.models.intelligence import CustomerFeedback
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_order_filters, apply_return_filters


def compute_customer_intelligence(
    db: Session,
    *,
    viewer: User | None = None,
    filters: AnalyticsFilterParams | None = None,
) -> dict[str, Any]:
    """Analyze customer purchase/return cadence, CLV retention, and behavior indicators."""
    f = filters or AnalyticsFilterParams()
    perms = (
        get_role_permissions(viewer.role.name if viewer.role else "viewer", viewer)
        if viewer is not None
        else set()
    )

    customers = {c.id: c for c in db.scalars(select(Customer)).all()}

    order_stmt = (
        select(Order.id, Order.customer_id, Order.total_amount, Order.order_date)
        .select_from(Order)
        .join(OrderItem, Order.id == OrderItem.order_id)
        .join(Product, OrderItem.product_id == Product.id)
    )
    order_stmt = apply_order_filters(order_stmt, f)
    seen_orders: dict[uuid.UUID, tuple[uuid.UUID, float]] = {}
    for row in db.execute(order_stmt).all():
        seen_orders[row.id] = (row.customer_id, float(row.total_amount))

    cust_orders: dict[uuid.UUID, int] = defaultdict(int)
    cust_spend: dict[uuid.UUID, float] = defaultdict(float)
    for cid, amt in seen_orders.values():
        cust_orders[cid] += 1
        cust_spend[cid] += amt

    ret_stmt = (
        select(
            ReturnRequest.id.label("ret_id"),
            ReturnRequest.customer_id,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            ReturnReason.name.label("reason_name"),
            ReturnReason.code.label("reason_code"),
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    ret_stmt = apply_return_filters(ret_stmt, f)
    ret_rows = db.execute(ret_stmt).all()

    cust_ret_ids: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    cust_ret_val: dict[uuid.UUID, float] = defaultdict(float)
    cust_reasons: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in ret_rows:
        cust_ret_ids[row.customer_id].add(row.ret_id)
        cust_ret_val[row.customer_id] += float(row.unit_price) * int(row.quantity)
        cust_reasons[row.customer_id][row.reason_name] += int(row.quantity)

    neg_feedback: dict[uuid.UUID, int] = defaultdict(int)
    for fb in db.scalars(select(CustomerFeedback)).all():
        if fb.sentiment_label == "negative":
            neg_feedback[fb.customer_id] += 1

    profiles: list[dict[str, Any]] = []
    segment_stats: dict[str, dict[str, float]] = defaultdict(
        lambda: {"customers": 0.0, "orders": 0.0, "returns": 0.0, "clv": 0.0, "ret_val": 0.0}
    )

    for cid, cust in customers.items():
        ord_cnt = cust_orders.get(cid, 0)
        ret_cnt = len(cust_ret_ids.get(cid, set()))
        if ord_cnt == 0 and ret_cnt == 0:
            continue

        ret_rate = round((ret_cnt / ord_cnt * 100.0) if ord_cnt > 0 else 0.0, 2)
        gross_clv = round(max(float(cust.lifetime_value), cust_spend.get(cid, 0.0)), 2)
        ret_val = round(cust_ret_val.get(cid, 0.0), 2)
        net_clv = round(max(0.0, gross_clv - ret_val), 2)

        indicators: list[str] = []
        if ret_cnt >= 3 and ret_rate >= 40.0:
            indicators.append(f"Repeated returns ({ret_cnt} of {ord_cnt} orders)")
        if ret_val >= 350.0:
            indicators.append(f"Elevated cumulative return value (${ret_val:.2f})")
        if neg_feedback.get(cid, 0) >= 2:
            indicators.append(f"{neg_feedback[cid]} negative post-return feedback records")

        if len(indicators) >= 2:
            risk_indicator = "review_recommended"
        elif len(indicators) == 1:
            risk_indicator = "elevated"
        else:
            risk_indicator = "low"

        reasons_map = cust_reasons.get(cid, {})
        top_reason = max(reasons_map.items(), key=lambda kv: kv[1])[0] if reasons_map else "None"
        satisfaction_score = round(
            max(1.0, 5.0 - (ret_rate / 25.0) - 0.35 * neg_feedback.get(cid, 0)), 2
        )

        raw_profile = {
            "customer_id": str(cid),
            "external_ref": cust.external_ref,
            "full_name": cust.full_name,
            "email": cust.email,
            "phone": cust.phone,
            "region": cust.region,
            "segment": cust.segment,
            "total_orders": ord_cnt,
            "total_returns": ret_cnt,
            "return_rate_pct": ret_rate,
            "gross_clv": gross_clv,
            "returned_value": ret_val,
            "net_clv": net_clv,
            "top_return_reason": top_reason,
            "satisfaction_indicator": satisfaction_score,
            "risk_indicator_level": risk_indicator,
            "explainable_indicators": indicators,
            "automated_action_taken": "none_advisory_only",
        }
        profiles.append(apply_customer_pii_policy(raw_profile, perms))

        seg = segment_stats[cust.segment]
        seg["customers"] += 1
        seg["orders"] += ord_cnt
        seg["returns"] += ret_cnt
        seg["clv"] += net_clv
        seg["ret_val"] += ret_val

    profiles.sort(key=lambda x: (x["total_returns"], x["return_rate_pct"]), reverse=True)
    repeat_returners = [p for p in profiles if p["total_returns"] >= 2]
    segmentation = [
        {
            "segment": seg,
            "customer_count": int(vals["customers"]),
            "total_orders": int(vals["orders"]),
            "total_returns": int(vals["returns"]),
            "return_rate_pct": round(
                (vals["returns"] / vals["orders"] * 100.0) if vals["orders"] > 0 else 0.0, 2
            ),
            "net_clv_total": round(vals["clv"], 2),
            "returned_value": round(vals["ret_val"], 2),
        }
        for seg, vals in sorted(segment_stats.items())
    ]

    return {
        "customers": profiles[:100],
        "repeat_returners": repeat_returners[:25],
        "segmentation": segmentation,
        "summary": {
            "active_customers": len(profiles),
            "repeat_returner_count": len(repeat_returners),
            "review_recommended_count": sum(
                1 for p in profiles if p["risk_indicator_level"] == "review_recommended"
            ),
        },
    }


def get_customer_return_history(
    db: Session, customer_id: uuid.UUID, *, viewer: User | None = None
) -> dict[str, Any]:
    """Return detailed return history and explainable indicators for a single customer."""
    cust = db.get(Customer, customer_id)
    if cust is None:
        raise DomainNotFoundError("Customer not found")

    intel = compute_customer_intelligence(
        db, viewer=viewer, filters=AnalyticsFilterParams(customer_id=customer_id)
    )
    profile = intel["customers"][0] if intel["customers"] else {"customer_id": str(customer_id)}

    rows = db.execute(
        select(
            ReturnRequest.return_number,
            ReturnRequest.status,
            ReturnRequest.resolution_type,
            ReturnRequest.requested_at,
            ReturnReason.name.label("reason_name"),
        )
        .select_from(ReturnRequest)
        .outerjoin(ReturnReason, ReturnRequest.primary_reason_id == ReturnReason.id)
        .where(ReturnRequest.customer_id == customer_id)
        .order_by(ReturnRequest.requested_at.desc())
        .limit(30)
    ).all()

    return {
        "profile": profile,
        "return_history": [
            {
                "return_number": r.return_number,
                "status": r.status,
                "resolution_type": r.resolution_type,
                "requested_at": r.requested_at.isoformat(),
                "reason": r.reason_name or "Other",
            }
            for r in rows
        ],
    }
