"""Section 7: Evidence-backed intelligent recommendation engine (zero unsupported guarantees)."""

import uuid
from collections import Counter, defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainNotFoundError
from app.models.catalog import Product
from app.models.intelligence import CustomerFeedback, Recommendation
from app.models.orders import Order
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.services.supplier_analytics import compute_supplier_analytics

PRIORITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _upsert_recommendation(
    db: Session,
    *,
    problem_title: str,
    category: str,
    target_entity_type: str,
    target_entity_id: str,
    evidence: dict[str, Any],
    recommended_action: str,
    potential_impact: str,
    priority: str,
) -> Recommendation:
    existing = db.scalar(
        select(Recommendation).where(
            Recommendation.category == category,
            Recommendation.target_entity_type == target_entity_type,
            Recommendation.target_entity_id == target_entity_id,
        )
    )
    if existing is not None:
        existing.problem_title = problem_title
        existing.evidence = evidence
        existing.recommended_action = recommended_action
        existing.potential_impact = potential_impact
        existing.priority = priority
        return existing

    rec = Recommendation(
        problem_title=problem_title,
        category=category,
        target_entity_type=target_entity_type,
        target_entity_id=target_entity_id,
        evidence=evidence,
        recommended_action=recommended_action,
        potential_impact=potential_impact,
        priority=priority,
        status="open",
    )
    db.add(rec)
    return rec


def generate_recommendations(db: Session) -> dict[str, Any]:
    """Synthesize practical return-reduction recommendations strictly from observed telemetry."""
    products = {p.id: p for p in db.scalars(select(Product)).all()}
    ret_rows = db.execute(
        select(
            ReturnItem.product_id,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            ReturnItem.recovery_value,
            ReturnItem.processing_cost,
            ReturnReason.code.label("reason_code"),
            Order.shipping_carrier,
            Order.delivery_duration_days,
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    ).all()

    sku_reason_counts: dict[uuid.UUID, Counter[str]] = defaultdict(Counter)
    sku_net_cost: dict[uuid.UUID, float] = defaultdict(float)
    sku_total_ret: Counter[uuid.UUID] = Counter()
    carrier_late: Counter[str] = Counter()
    carrier_late_val: dict[str, float] = defaultdict(float)

    for r in ret_rows:
        qty = int(r.quantity)
        net = max(
            0.0,
            float(r.unit_price) * qty + float(r.processing_cost) - float(r.recovery_value),
        )
        sku_reason_counts[r.product_id][r.reason_code] += qty
        sku_net_cost[r.product_id] += net
        sku_total_ret[r.product_id] += qty
        if r.reason_code == "late_delivery" or (r.delivery_duration_days or 0) >= 6:
            carrier_late[r.shipping_carrier] += qty
            carrier_late_val[r.shipping_carrier] += net

    fb_appearance: Counter[uuid.UUID] = Counter()
    for fb in db.scalars(select(CustomerFeedback)).all():
        low = fb.feedback_text.lower()
        if any(k in low for k in ("color", "photos", "appearance", "finish", "listing")):
            fb_appearance[fb.product_id] += 1

    sup_data = compute_supplier_analytics(db)
    generated: list[Recommendation] = []

    # 1. Product descriptions & 2. Sizing charts & 4. Packaging & 7. Imagery (per SKU)
    for pid, prod in products.items():
        rc_map = sku_reason_counts.get(pid, Counter())
        net_val = round(sku_net_cost.get(pid, 0.0), 2)

        desc_hits = rc_map["not_as_described"] + rc_map["compatibility_issue"]
        low_desc = float(prod.description_accuracy_score) < 0.85 and sku_total_ret[pid] >= 2
        if desc_hits >= 2 or low_desc:
            generated.append(
                _upsert_recommendation(
                    db,
                    problem_title=(
                        f"Clarify specs & compatibility for {prod.sku} ({prod.name})"
                    ),
                    category="description_accuracy",
                    target_entity_type="product",
                    target_entity_id=str(pid),
                    evidence={
                        "sku": prod.sku,
                        "mismatch_or_compatibility_units": desc_hits,
                        "description_accuracy_score": float(prod.description_accuracy_score),
                    },
                    recommended_action=(
                        "Update PDP technical specifications, connector/model compatibility notes, "
                        "and 'What is in the box' summary."
                    ),
                    potential_impact=(
                        f"Addresses ${net_val:,.2f} in observed historical net return exposure "
                        f"for {prod.sku} without assuming fixed percentage guarantees."
                    ),
                    priority="high" if desc_hits >= 4 else "medium",
                )
            )

        size_hits = rc_map["wrong_size"]
        if size_hits >= 2 or (not prod.has_sizing_chart and size_hits >= 1):
            generated.append(
                _upsert_recommendation(
                    db,
                    problem_title=f"Publish verified sizing chart for {prod.sku} ({prod.name})",
                    category="sizing_fit",
                    target_entity_type="product",
                    target_entity_id=str(pid),
                    evidence={
                        "sku": prod.sku,
                        "wrong_size_units": size_hits,
                        "has_sizing_chart": prod.has_sizing_chart,
                    },
                    recommended_action=(
                        "Add exact garment measurements, fit model notes, and fit-guidance "
                        "badges directly beside the size selector."
                    ),
                    potential_impact=(
                        f"Targets {size_hits} observed size-related returns "
                        f"(${net_val:,.2f} historical SKU net impact)."
                    ),
                    priority="high" if size_hits >= 4 or not prod.has_sizing_chart else "medium",
                )
            )

        pkg_hits = rc_map["product_damaged"] + rc_map["packaging_issue"]
        if pkg_hits >= 2:
            generated.append(
                _upsert_recommendation(
                    db,
                    problem_title=f"Reinforce protective packaging for {prod.sku} ({prod.name})",
                    category="packaging_upgrade",
                    target_entity_type="product",
                    target_entity_id=str(pid),
                    evidence={
                        "sku": prod.sku,
                        "damaged_units": rc_map["product_damaged"],
                        "packaging_issue_units": rc_map["packaging_issue"],
                    },
                    recommended_action=(
                        "Switch to double-wall corrugated cartons with molded corner protection "
                        "and internal void fill before courier handoff."
                    ),
                    potential_impact=(
                        f"Targets {pkg_hits} damage/packaging returns observed for {prod.sku} "
                        f"(${net_val:,.2f} historical SKU net impact)."
                    ),
                    priority="critical" if pkg_hits >= 5 else "high",
                )
            )

        color_hits = rc_map["wrong_color"] + fb_appearance[pid]
        if color_hits >= 2:
            generated.append(
                _upsert_recommendation(
                    db,
                    problem_title=f"Update color-calibrated imagery for {prod.sku} ({prod.name})",
                    category="product_imagery",
                    target_entity_type="product",
                    target_entity_id=str(pid),
                    evidence={
                        "sku": prod.sku,
                        "wrong_color_units": rc_map["wrong_color"],
                        "appearance_feedback_mentions": fb_appearance[pid],
                    },
                    recommended_action=(
                        "Capture natural-light studio photographs showing material texture, "
                        "close-up ports, and accurate color swatches."
                    ),
                    potential_impact=(
                        f"Addresses {color_hits} visual/appearance expectation mismatches logged "
                        f"for {prod.sku}."
                    ),
                    priority="medium",
                )
            )

    # 3. Investigate suppliers with recurring quality issues
    for sup in sup_data["flagged_suppliers"]:
        generated.append(
            _upsert_recommendation(
                db,
                problem_title=f"Audit quality controls with supplier {sup['name']}",
                category="supplier_audit",
                target_entity_type="supplier",
                target_entity_id=sup["supplier_id"],
                evidence={
                    "supplier_name": sup["name"],
                    "return_rate_pct": sup["return_rate_pct"],
                    "defect_count": sup["defect_count"],
                    "performance_score": sup["performance_score"],
                },
                recommended_action=sup["recommendation"],
                potential_impact=(
                    f"Covers {sup['returned_units']} returned units "
                    f"(${sup['returned_value']:,.2f} gross returned value) from {sup['name']}."
                ),
                priority="critical" if sup["status_tier"] == "critical_review" else "high",
            )
        )

    # 5. Review delivery partners linked to late deliveries
    for carrier, late_cnt in carrier_late.items():
        if late_cnt >= 3:
            val_at_stake = round(carrier_late_val[carrier], 2)
            generated.append(
                _upsert_recommendation(
                    db,
                    problem_title=f"Review transit SLAs with delivery partner {carrier}",
                    category="delivery_partner",
                    target_entity_type="carrier",
                    target_entity_id=carrier,
                    evidence={
                        "carrier": carrier,
                        "late_or_slow_return_units": late_cnt,
                        "observed_net_impact": val_at_stake,
                    },
                    recommended_action=(
                        f"Audit {carrier} hub transit times, adjust regional cutoff promises, and "
                        "shift time-sensitive lanes to faster tiers."
                    ),
                    potential_impact=(
                        f"Addresses {late_cnt} delivery-related return units (${val_at_stake:,.2f} "
                        "observed net cost)."
                    ),
                    priority="high" if late_cnt >= 6 else "medium",
                )
            )

    # 6. Inspect product batches with unusually high return rates
    for batch in sup_data["batch_analysis"]:
        if batch["batch_code"] != "UNSPECIFIED" and (
            batch["defect_count"] >= 2 or batch["returned_units"] >= 5
        ):
            generated.append(
                _upsert_recommendation(
                    db,
                    problem_title=(
                        f"Quarantine & inspect production batch {batch['batch_code']} "
                        f"({batch['supplier_name']})"
                    ),
                    category="batch_inspection",
                    target_entity_type="batch",
                    target_entity_id=f"{batch['supplier_id']}:{batch['batch_code']}",
                    evidence=batch,
                    recommended_action=(
                        f"Hold unsold stock in lot {batch['batch_code']} for incoming QA sampling "
                        "across affected SKUs before further outbound fulfillment."
                    ),
                    potential_impact=(
                        f"Isolates lot accounting for {batch['returned_units']} returned units and "
                        f"{batch['defect_count']} confirmed QC defects."
                    ),
                    priority="critical" if batch["defect_count"] >= 4 else "high",
                )
            )

    db.commit()
    return {"recommendations_generated_or_updated": len(generated)}


def list_recommendations(
    db: Session,
    *,
    category: str | None = None,
    priority: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    stmt = select(Recommendation)
    if category:
        stmt = stmt.where(Recommendation.category == category)
    if priority:
        stmt = stmt.where(Recommendation.priority == priority)
    if status:
        stmt = stmt.where(Recommendation.status == status)

    rows = db.scalars(stmt).all()
    rows.sort(key=lambda r: (PRIORITY_RANK.get(r.priority, 99), r.created_at))
    return [
        {
            "id": str(r.id),
            "problem_title": r.problem_title,
            "category": r.category,
            "target_entity_type": r.target_entity_type,
            "target_entity_id": r.target_entity_id,
            "evidence": r.evidence,
            "recommended_action": r.recommended_action,
            "potential_impact": r.potential_impact,
            "priority": r.priority,
            "status": r.status,
            "assigned_to_user_id": str(r.assigned_to_user_id) if r.assigned_to_user_id else None,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]


def update_recommendation_status(
    db: Session,
    *,
    recommendation_id: uuid.UUID,
    status: str,
    assigned_to_user_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None:
        raise DomainNotFoundError("Recommendation not found")
    rec.status = status
    if assigned_to_user_id is not None:
        rec.assigned_to_user_id = assigned_to_user_id
    db.commit()
    db.refresh(rec)
    return {
        "id": str(rec.id),
        "problem_title": rec.problem_title,
        "category": rec.category,
        "priority": rec.priority,
        "status": rec.status,
        "assigned_to_user_id": str(rec.assigned_to_user_id) if rec.assigned_to_user_id else None,
        "updated_at": rec.updated_at.isoformat(),
    }
