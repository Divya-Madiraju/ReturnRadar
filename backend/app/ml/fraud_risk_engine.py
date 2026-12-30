"""Module 11: Explainable return fraud & abuse risk engine (advisory investigation indicators)."""

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import numpy as np
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.rbac import apply_customer_pii_policy
from app.models.auth import User
from app.models.intelligence import RiskAssessment
from app.models.orders import Customer, Order
from app.models.returns import Replacement, ReturnItem, ReturnRequest

NON_PUNITIVE_NOTICE = (
    "Advisory indicator only: requires human review before any account or policy action; "
    "no automated customer penalty or restriction is applied."
)


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _tier_from_score(score: float) -> str:
    if score >= 65.0:
        return "high"
    if score >= 35.0:
        return "elevated"
    return "low"


def _upsert_risk_assessment(
    db: Session,
    *,
    subject_type: str,
    subject_id: str,
    risk_score: float,
    signals: list[dict[str, Any]],
    explanation: str,
) -> RiskAssessment:
    tier = _tier_from_score(risk_score)
    existing = db.scalar(
        select(RiskAssessment).where(
            RiskAssessment.subject_type == subject_type,
            RiskAssessment.subject_id == subject_id,
        )
    )
    if existing is not None:
        existing.risk_score = Decimal(f"{risk_score:.3f}")
        existing.risk_tier = tier
        existing.signals = signals
        existing.explanation = explanation
        return existing

    rec = RiskAssessment(
        subject_type=subject_type,
        subject_id=subject_id,
        risk_score=Decimal(f"{risk_score:.3f}"),
        risk_tier=tier,
        signals=signals,
        explanation=explanation,
        investigation_status="pending_review",
    )
    db.add(rec)
    return rec


def run_fraud_risk_scan(db: Session) -> dict[str, Any]:
    """Evaluate explainable return risk signals across customers and staff without penalizing."""
    customers = {c.id: c for c in db.scalars(select(Customer)).all()}
    orders = db.scalars(select(Order)).all()
    returns = db.scalars(
        select(ReturnRequest)
        .options(
            selectinload(ReturnRequest.items),
            selectinload(ReturnRequest.refunds),
            selectinload(ReturnRequest.replacements),
        )
    ).all()

    orders_by_id = {o.id: o for o in orders}
    cust_orders: dict[Any, list[Order]] = defaultdict(list)
    for o in orders:
        cust_orders[o.customer_id].append(o)

    cust_returns: dict[Any, list[ReturnRequest]] = defaultdict(list)
    agent_returns: dict[Any, list[ReturnRequest]] = defaultdict(list)
    for r in returns:
        cust_returns[r.customer_id].append(r)
        if r.assigned_agent_id is not None:
            agent_returns[r.assigned_agent_id].append(r)

    created_or_updated: list[RiskAssessment] = []

    # Cohort baselines
    ret_counts = [len(v) for v in cust_returns.values()]
    avg_cust_returns = float(np.mean(ret_counts)) if ret_counts else 1.0

    # 1. Customer risk scoring
    for cust_id, cust_rets in cust_returns.items():
        if not cust_rets:
            continue
        c_orders = cust_orders.get(cust_id, [])
        order_count = max(1, len(c_orders))
        return_rate = len(cust_rets) / order_count

        signals: list[dict[str, Any]] = []
        score = 0.0

        # Signal A: Unusual return frequency
        if len(cust_rets) >= 3 and return_rate >= 0.4:
            weight = min(28.0, 12.0 + len(cust_rets) * 3.0 + return_rate * 10.0)
            score += weight
            signals.append(
                {
                    "signal": "unusual_return_frequency",
                    "weight": round(weight, 1),
                    "observed": len(cust_rets),
                    "baseline": round(avg_cust_returns, 2),
                    "detail": (
                        f"{len(cust_rets)} returns across {order_count} orders "
                        f"({return_rate * 100:.0f}% vs cohort avg {avg_cust_returns:.1f})."
                    ),
                }
            )

        # Signal B: Repeated high-value returns
        ret_values = [
            sum(float(it.unit_price) * it.quantity for it in r.items) for r in cust_rets
        ]
        high_val_count = sum(1 for v in ret_values if v >= 150.0)
        total_ret_val = sum(ret_values)
        if high_val_count >= 2 or total_ret_val >= 400.0:
            weight = min(24.0, 10.0 + high_val_count * 4.5 + min(10.0, total_ret_val / 150.0))
            score += weight
            signals.append(
                {
                    "signal": "repeated_high_value_returns",
                    "weight": round(weight, 1),
                    "observed": round(total_ret_val, 2),
                    "baseline": 400.0,
                    "detail": (
                        f"${total_ret_val:.2f} returned across {high_val_count} high-value "
                        "claim(s) >= $150."
                    ),
                }
            )

        # Signal C: Suspicious refund patterns (rapid refunds <=7 days or policy overrides)
        refund_dates = sorted(
            _utc(rf.processed_at or rf.created_at)
            for r in cust_rets
            for rf in r.refunds
        )
        rapid_refunds = sum(
            1
            for i in range(1, len(refund_dates))
            if (refund_dates[i] - refund_dates[i - 1]).days <= 7
        )
        override_cnt = sum(
            1 for r in cust_rets if not r.policy_eligible or r.policy_override_reason
        )
        if rapid_refunds >= 1 or override_cnt >= 2:
            weight = min(20.0, rapid_refunds * 8.0 + override_cnt * 7.0)
            score += weight
            signals.append(
                {
                    "signal": "suspicious_refund_pattern",
                    "weight": round(weight, 1),
                    "observed": rapid_refunds + override_cnt,
                    "baseline": 0,
                    "detail": (
                        f"{rapid_refunds} rapid refund pair(s) within 7 days and "
                        f"{override_cnt} policy-override return(s)."
                    ),
                }
            )

        # Signal D: Duplicate return requests (same order or same product returned repeatedly)
        product_hits: dict[Any, int] = defaultdict(int)
        order_hits: dict[Any, int] = defaultdict(int)
        for r in cust_rets:
            order_hits[r.order_id] += 1
            for it in r.items:
                product_hits[it.product_id] += 1
        dup_products = sum(1 for cnt in product_hits.values() if cnt >= 2)
        dup_orders = sum(1 for cnt in order_hits.values() if cnt >= 2)
        if dup_products >= 1 or dup_orders >= 1:
            weight = min(18.0, dup_orders * 10.0 + dup_products * 8.0)
            score += weight
            signals.append(
                {
                    "signal": "duplicate_return_requests",
                    "weight": round(weight, 1),
                    "observed": dup_orders + dup_products,
                    "baseline": 0,
                    "detail": (
                        f"{dup_orders} order(s) and {dup_products} SKU(s) appear in "
                        "multiple separate return claims."
                    ),
                }
            )

        # Signal E: Repeated product replacement requests
        rep_count = sum(len(r.replacements) for r in cust_rets)
        if rep_count >= 2:
            weight = min(16.0, 8.0 + rep_count * 3.0)
            score += weight
            signals.append(
                {
                    "signal": "repeated_replacement_requests",
                    "weight": round(weight, 1),
                    "observed": rep_count,
                    "baseline": 1,
                    "detail": f"{rep_count} replacement fulfillment requests recorded.",
                }
            )

        # Signal F: Abnormal transaction behavior (rapid return after delivery + high value)
        fast_high_returns = 0
        for r in cust_rets:
            ord_obj = orders_by_id.get(r.order_id)
            if ord_obj and ord_obj.delivered_at and float(ord_obj.total_amount) >= 180.0:
                delta_days = (_utc(r.requested_at) - _utc(ord_obj.delivered_at)).days
                if 0 <= delta_days <= 2:
                    fast_high_returns += 1
        distinct_methods = len({o.payment_method for o in c_orders})
        if fast_high_returns >= 1 or (distinct_methods >= 3 and return_rate >= 0.45):
            weight = min(15.0, fast_high_returns * 7.0 + max(0, distinct_methods - 1) * 3.0)
            score += weight
            signals.append(
                {
                    "signal": "abnormal_transaction_behavior",
                    "weight": round(weight, 1),
                    "observed": fast_high_returns,
                    "baseline": 0,
                    "detail": (
                        f"{fast_high_returns} high-value order(s) returned within 48h of delivery; "
                        f"{distinct_methods} payment method(s) used."
                    ),
                }
            )

        final_score = round(min(99.0, score), 2)
        if final_score >= 25.0 and signals:
            cust = customers.get(cust_id)
            label = cust.full_name if cust else str(cust_id)
            top_names = ", ".join(s["signal"].replace("_", " ") for s in signals[:3])
            explanation = (
                f"Customer {label} flagged with advisory risk score {final_score:.1f}/100 "
                f"due to {top_names}. {NON_PUNITIVE_NOTICE}"
            )
            created_or_updated.append(
                _upsert_risk_assessment(
                    db,
                    subject_type="customer",
                    subject_id=str(cust_id),
                    risk_score=final_score,
                    signals=signals,
                    explanation=explanation,
                )
            )

    # 2. Employee / internal activity risk scoring
    users_by_id = {u.id: u for u in db.scalars(select(User)).all()}
    all_refund_amts = [
        float(rf.amount) for r in returns for rf in r.refunds
    ]
    team_avg_refund = float(np.mean(all_refund_amts)) if all_refund_amts else 50.0

    for uid, emp_rets in agent_returns.items():
        if len(emp_rets) < 4:
            continue
        overrides = sum(
            1 for r in emp_rets if not r.policy_eligible or r.policy_override_reason
        )
        ov_rate = overrides / len(emp_rets)
        emp_refunds = [float(rf.amount) for r in emp_rets for rf in r.refunds]
        emp_avg_refund = float(np.mean(emp_refunds)) if emp_refunds else 0.0

        emp_signals: list[dict[str, Any]] = []
        emp_score = 0.0
        if ov_rate >= 0.30:
            w = min(55.0, 20.0 + ov_rate * 45.0)
            emp_score += w
            emp_signals.append(
                {
                    "signal": "unusual_employee_override_rate",
                    "weight": round(w, 1),
                    "observed": round(ov_rate * 100.0, 1),
                    "baseline": 10.0,
                    "detail": (
                        f"{overrides} policy overrides across {len(emp_rets)} handled returns."
                    ),
                }
            )
        if emp_refunds and emp_avg_refund > team_avg_refund * 1.65:
            w = min(35.0, 15.0 + (emp_avg_refund / max(1.0, team_avg_refund)) * 8.0)
            emp_score += w
            emp_signals.append(
                {
                    "signal": "elevated_employee_refund_average",
                    "weight": round(w, 1),
                    "observed": round(emp_avg_refund, 2),
                    "baseline": round(team_avg_refund, 2),
                    "detail": (
                        f"Avg refund ${emp_avg_refund:.2f} vs baseline ${team_avg_refund:.2f}."
                    ),
                }
            )

        if emp_score >= 30.0 and emp_signals:
            usr = users_by_id.get(uid)
            usr_label = usr.full_name if usr else str(uid)
            created_or_updated.append(
                _upsert_risk_assessment(
                    db,
                    subject_type="employee",
                    subject_id=str(uid),
                    risk_score=round(min(98.0, emp_score), 2),
                    signals=emp_signals,
                    explanation=(
                        f"Internal staff account {usr_label} surfaced for QA audit "
                        f"({emp_score:.1f}/100). Advisory quality check only."
                    ),
                )
            )

    db.commit()
    return {
        "customers_evaluated": len(cust_returns),
        "employees_evaluated": len(agent_returns),
        "assessments_flagged": len(created_or_updated),
    }


def list_risk_assessments(
    db: Session,
    *,
    subject_type: str | None = None,
    risk_tier: str | None = None,
    investigation_status: str | None = None,
    user_permissions: set[str] | None = None,
) -> list[dict[str, Any]]:
    stmt = select(RiskAssessment).order_by(
        desc(RiskAssessment.risk_score), desc(RiskAssessment.updated_at)
    )
    if subject_type:
        stmt = stmt.where(RiskAssessment.subject_type == subject_type)
    if risk_tier:
        stmt = stmt.where(RiskAssessment.risk_tier == risk_tier)
    if investigation_status:
        stmt = stmt.where(RiskAssessment.investigation_status == investigation_status)

    rows = db.scalars(stmt).all()
    customers_by_id = {str(c.id): c for c in db.scalars(select(Customer)).all()}
    users_by_id = {str(u.id): u for u in db.scalars(select(User)).all()}
    perms = user_permissions or set()

    items: list[dict[str, Any]] = []
    for r in rows:
        subject_info: dict[str, Any] = {"id": r.subject_id, "label": r.subject_id}
        if r.subject_type == "customer" and r.subject_id in customers_by_id:
            cust = customers_by_id[r.subject_id]
            raw_cust = {
                "id": str(cust.id),
                "label": cust.full_name,
                "email": cust.email,
                "phone": cust.phone,
                "segment": cust.segment,
            }
            subject_info = apply_customer_pii_policy(raw_cust, perms)
        elif r.subject_type == "employee" and r.subject_id in users_by_id:
            usr = users_by_id[r.subject_id]
            subject_info = {"id": str(usr.id), "label": usr.full_name, "email": usr.email}

        items.append(
            {
                "id": str(r.id),
                "subject_type": r.subject_type,
                "subject_id": r.subject_id,
                "subject": subject_info,
                "risk_score": float(r.risk_score),
                "risk_tier": r.risk_tier,
                "signals": r.signals,
                "explanation": r.explanation,
                "investigation_status": r.investigation_status,
                "assigned_investigator_id": (
                    str(r.assigned_investigator_id) if r.assigned_investigator_id else None
                ),
                "resolution_notes": r.resolution_notes,
                "updated_at": r.updated_at.isoformat(),
            }
        )
    return items


def _ensure_unused_imports() -> tuple[type[Replacement], type[ReturnItem]]:
    return Replacement, ReturnItem
