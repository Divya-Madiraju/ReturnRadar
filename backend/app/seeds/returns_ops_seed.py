"""Deterministic synthetic generator for returns, refunds, QC, shipments, and feedback.

All records are explicitly flagged as synthetic test/demo data (`is_synthetic=True`).
"""

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.auth import User
from app.models.catalog import Product, Warehouse
from app.models.intelligence import CustomerFeedback, ProductReview
from app.models.operations import ProductDefect, ProductInspection, ReturnShipment
from app.models.orders import Customer, Order
from app.models.returns import (
    Exchange,
    Refund,
    Replacement,
    ReturnItem,
    ReturnReason,
    ReturnRequest,
)
from app.services.reason_taxonomy_service import ensure_default_return_reasons

_FEEDBACK_TEMPLATES: dict[str, list[str]] = {
    "wrong_size": [
        "Size ran noticeably smaller than expected; sizing chart was missing or unclear.",
        "Fit was far too tight across the shoulders, exchanging for a larger size.",
    ],
    "defective_product": [
        "Unit stopped powering on after two days and exhibited audio distortion.",
        "Item arrived dead on arrival with intermittent power failure.",
    ],
    "product_damaged": [
        "Item arrived cracked in the parcel because outer box had minimal cushioning.",
        "Glassware shattered in transit; packaging lacked corner protection.",
    ],
    "packaging_issue": [
        "Outer shipping box was crushed and inner seal arrived torn.",
        "Bottle leaked inside poorly padded carton.",
    ],
    "not_as_described": [
        "Product specifications did not match the listing photos or port details.",
        "Material feel and finish differed significantly from the product description.",
    ],
    "late_delivery": [
        "Delivery arrived six days past the promised event window.",
        "Carrier delayed shipment repeatedly so item was no longer needed in time.",
    ],
    "compatibility_issue": [
        "Dock failed to recognize external display and voltage specification conflicted.",
        "Connector was incompatible with our workstation model despite listing claims.",
    ],
    "poor_quality": [
        "Stitching frayed on first wear and material felt flimsy.",
        "Build quality was weak for the price tier.",
    ],
    "changed_mind": [
        "No longer needed the item after reviewing alternatives.",
        "Ordered as an extra backup and decided not to keep it.",
    ],
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _pick_return_probability(order: Order, prod: Product, cust: Customer) -> float:
    prob = 0.08
    if not prod.has_sizing_chart:
        prob += 0.16
    if prod.batch_code in {"B-EL-DEFECT9", "B-HM-FRAG1"}:
        prob += 0.18
    if float(prod.description_accuracy_score) < 0.80:
        prob += 0.08
    if order.delivery_duration_days and order.delivery_duration_days >= 6:
        prob += 0.10
    if cust.segment == "frequent_returner":
        prob += 0.24
    # Recent surge on defective audio batch for anomaly & trend testing
    now = datetime.now(UTC)
    ord_dt = order.order_date if order.order_date.tzinfo else order.order_date.replace(tzinfo=UTC)
    if prod.sku == "VT-ANC-11" and (now - ord_dt).days <= 21:
        prob += 0.30
    return min(0.75, prob)


def _pick_reason_code(rng: random.Random, order: Order, prod: Product) -> str:
    if prod.batch_code == "B-EL-DEFECT9":
        return rng.choices(
            ["defective_product", "compatibility_issue", "not_as_described"],
            weights=[0.55, 0.25, 0.20],
        )[0]
    if prod.batch_code == "B-HM-FRAG1":
        return rng.choices(
            ["product_damaged", "packaging_issue", "poor_quality"],
            weights=[0.52, 0.35, 0.13],
        )[0]
    if not prod.has_sizing_chart:
        return rng.choices(
            ["wrong_size", "wrong_color", "changed_mind"],
            weights=[0.68, 0.14, 0.18],
        )[0]
    if order.delivery_duration_days and order.delivery_duration_days >= 6:
        return rng.choices(
            ["late_delivery", "changed_mind", "packaging_issue"],
            weights=[0.58, 0.24, 0.18],
        )[0]
    return rng.choices(
        ["changed_mind", "poor_quality", "not_as_described", "missing_accessories", "other"],
        weights=[0.36, 0.22, 0.18, 0.12, 0.12],
    )[0]


def seed_returns_operations_and_feedback(
    db: Session,
    *,
    users: dict[str, User],
    warehouses: list[Warehouse],
) -> dict[str, int]:
    """Generate realistic return requests, refunds, QC inspections, shipments, and feedback."""
    existing_returns = db.scalars(
        select(ReturnRequest).where(ReturnRequest.is_synthetic.is_(True))
    ).all()
    if len(existing_returns) >= 40:
        return {"returns": len(existing_returns)}

    reasons_by_code: dict[str, ReturnReason] = ensure_default_return_reasons(db)
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.customer))
        .where(Order.is_synthetic.is_(True))
        .order_by(Order.order_date.asc())
    ).all()
    products_by_id = {p.id: p for p in db.scalars(select(Product)).all()}

    rng = random.Random(20261232)
    agent = users.get("return_manager") or next(iter(users.values()))
    inspector = users.get("qc_inspector") or agent
    now = datetime.now(UTC)
    label = get_settings().synthetic_data_label

    counts = {
        "returns": 0,
        "refunds": 0,
        "inspections": 0,
        "defects": 0,
        "shipments": 0,
        "feedback": 0,
        "reviews": 0,
    }

    for order in orders:
        if not order.items:
            continue
        first_item = order.items[0]
        prod = products_by_id.get(first_item.product_id)
        if prod is None:
            continue

        # Always generate a product review on ~25% of orders
        if rng.random() < 0.25:
            rating = rng.randint(2, 5) if prod.batch_code != "B-EL-DEFECT9" else rng.randint(1, 3)
            sentiment = "positive" if rating >= 4 else ("negative" if rating <= 2 else "neutral")
            rev_base = _ensure_utc(order.delivered_at or order.order_date)
            rev_dt = rev_base + timedelta(days=rng.randint(2, 10))
            db.add(
                ProductReview(
                    product_id=prod.id,
                    customer_id=order.customer_id,
                    rating=rating,
                    title=f"{label}: Verified Order Review",
                    review_text=(
                        f"[{label}] "
                        + (
                            "Works reliably and matches sizing expectations."
                            if sentiment == "positive"
                            else "Experienced build or specification issues after delivery."
                        )
                    ),
                    sentiment_label=sentiment,
                    sentiment_score=Decimal("0.7200" if sentiment == "positive" else "-0.6500"),
                    verified_purchase=True,
                    reviewed_at=min(rev_dt, now),
                )
            )
            counts["reviews"] += 1

        prob = _pick_return_probability(order, prod, order.customer)
        if rng.random() > prob:
            continue

        reason_code = _pick_reason_code(rng, order, prod)
        reason = reasons_by_code[reason_code]
        delivered_ref = order.delivered_at or order.order_date
        if delivered_ref.tzinfo is None:
            delivered_ref = delivered_ref.replace(tzinfo=UTC)
        req_at = min(now - timedelta(hours=2), delivered_ref + timedelta(days=rng.randint(1, 18)))

        age_hours = max(2.0, (now - req_at).total_seconds() / 3600.0)
        if age_hours > 96:
            status = rng.choices(
                ["Completed", "Rejected", "Refund Processing"],
                weights=[0.82, 0.09, 0.09],
            )[0]
        elif age_hours > 48:
            status = rng.choice(["Inspection Pending", "Received", "In Transit"])
        else:
            status = rng.choice(["Requested", "Under Review", "Approved", "Pickup Scheduled"])

        resolution = rng.choices(["refund", "exchange", "replacement"], weights=[0.74, 0.16, 0.10])[
            0
        ]
        if reason_code == "wrong_size":
            resolution = rng.choices(["exchange", "refund"], weights=[0.55, 0.45])[0]

        counts["returns"] += 1
        ret_num = f"SYN-RR-{counts['returns']:05d}"
        completed_at = (
            req_at + timedelta(hours=rng.uniform(22, 86)) if status == "Completed" else None
        )
        proc_hours = (
            Decimal(f"{(completed_at - req_at).total_seconds() / 3600.0:.2f}")
            if completed_at
            else None
        )

        # Determine realistic condition & recovery
        if reason_code in {"defective_product", "product_damaged"}:
            cond = "damaged"
            grade = "damaged"
            qc_dec = rng.choice(["repair", "dispose"])
            recovery_ratio = Decimal("0.20") if qc_dec == "repair" else Decimal("0.00")
            restocked_qty = 0
        elif reason_code == "packaging_issue":
            cond = "opened"
            grade = "minor_wear"
            qc_dec = "restock"
            recovery_ratio = Decimal("0.75")
            restocked_qty = first_item.quantity
        else:
            cond = "unopened"
            grade = "like_new"
            qc_dec = "restock"
            recovery_ratio = Decimal("0.92")
            restocked_qty = first_item.quantity

        item_gross = first_item.unit_price * Decimal(first_item.quantity)
        recovery_val = (item_gross * recovery_ratio).quantize(Decimal("0.01"))
        proc_cost = Decimal(f"{rng.uniform(3.50, 7.25):.2f}")

        req = ReturnRequest(
            return_number=ret_num,
            order_id=order.id,
            customer_id=order.customer_id,
            primary_reason_id=reason.id,
            assigned_agent_id=agent.id,
            status=status,
            resolution_type=resolution,
            requested_at=req_at,
            approved_at=req_at + timedelta(hours=4) if status != "Requested" else None,
            completed_at=completed_at,
            processing_hours=proc_hours,
            policy_eligible=True,
            notes=f"{label}: Synthetic return workflow sample",
            status_history=[
                {
                    "from_status": None,
                    "to_status": "Requested",
                    "changed_at": req_at.isoformat(),
                    "changed_by": agent.email,
                    "note": "Synthetic request created",
                }
            ],
            is_synthetic=True,
        )
        ret_item = ReturnItem(
            order_item_id=first_item.id,
            product_id=prod.id,
            reason_id=reason.id,
            quantity=first_item.quantity,
            unit_price=first_item.unit_price,
            condition_reported=cond,
            batch_code=prod.batch_code,
            recovery_value=recovery_val,
            processing_cost=proc_cost,
            restocked_qty=restocked_qty,
        )
        req.items.append(ret_item)
        db.add(req)
        db.flush()

        # Logistics shipment
        ship_cost = Decimal(f"{rng.uniform(6.20, 13.80):.2f}")
        rev_cost = Decimal(f"{rng.uniform(3.00, 6.50):.2f}")
        wh = rng.choice(warehouses)
        db.add(
            ReturnShipment(
                return_request_id=req.id,
                warehouse_id=wh.id,
                tracking_number=f"SYN-TRK-{counts['returns']:06d}",
                courier=order.shipping_carrier,
                status="received"
                if status in {"Received", "Inspection Pending", "Refund Processing", "Completed"}
                else "in_transit",
                pickup_scheduled_at=req_at + timedelta(hours=8),
                picked_up_at=req_at + timedelta(hours=24),
                received_at=req_at + timedelta(hours=54)
                if status in {"Received", "Completed"}
                else None,
                pickup_failed=rng.random() < 0.06,
                failure_reason="Customer unavailable at first pickup attempt"
                if rng.random() < 0.06
                else None,
                shipping_cost=ship_cost,
                reverse_logistics_cost=rev_cost,
                transit_hours=Decimal(f"{rng.uniform(22.0, 68.0):.2f}"),
            )
        )
        counts["shipments"] += 1

        # QC Inspection & Defect record
        if status in {"Inspection Pending", "Refund Processing", "Completed"}:
            insp = ProductInspection(
                return_request_id=req.id,
                return_item_id=ret_item.id,
                inspector_id=inspector.id,
                condition_grade=grade,
                qc_decision=qc_dec,
                restock_eligible=(qc_dec == "restock"),
                repair_eligible=(qc_dec == "repair"),
                disposal_required=(qc_dec == "dispose"),
                recovery_estimate=recovery_val,
                notes=f"{label}: Automated QC grade '{grade}' -> {qc_dec}",
                inspected_at=req_at + timedelta(hours=60),
            )
            db.add(insp)
            db.flush()
            counts["inspections"] += 1

            if reason_code in {"defective_product", "product_damaged", "poor_quality"}:
                db.add(
                    ProductDefect(
                        product_id=prod.id,
                        supplier_id=prod.supplier_id,
                        inspection_id=insp.id,
                        defect_code=reason_code.upper(),
                        severity="high" if prod.batch_code == "B-EL-DEFECT9" else "medium",
                        batch_code=prod.batch_code,
                        description=f"{label}: QC confirmed {reason.name}",
                    )
                )
                counts["defects"] += 1

        # Financial settlement
        if resolution == "refund" and status in {"Refund Processing", "Completed"}:
            db.add(
                Refund(
                    return_request_id=req.id,
                    amount=item_gross.quantize(Decimal("0.01")),
                    currency="USD",
                    refund_method="original_payment",
                    restocking_fee=Decimal("0.00"),
                    shipping_deducted=Decimal("0.00"),
                    processing_cost=proc_cost,
                    status="completed" if status == "Completed" else "processing",
                    processed_at=completed_at,
                    reference_number=f"SYN-RFD-{counts['returns']:06d}",
                )
            )
            counts["refunds"] += 1
        elif resolution == "replacement" and status == "Completed":
            db.add(
                Replacement(
                    return_request_id=req.id,
                    original_product_id=prod.id,
                    replacement_product_id=prod.id,
                    quantity=first_item.quantity,
                    fulfillment_cost=(prod.unit_cost * Decimal("0.65")).quantize(Decimal("0.01")),
                    status="dispatched",
                    shipped_at=completed_at,
                )
            )
        elif resolution == "exchange" and status == "Completed":
            db.add(
                Exchange(
                    return_request_id=req.id,
                    original_product_id=prod.id,
                    new_product_id=prod.id,
                    quantity=first_item.quantity,
                    price_difference=Decimal("0.00"),
                    status="completed",
                    completed_at=completed_at,
                )
            )

        # Customer feedback
        templates = _FEEDBACK_TEMPLATES.get(reason_code, _FEEDBACK_TEMPLATES["changed_mind"])
        fb_text = f"[{label}] {rng.choice(templates)}"
        neg_reasons = {"defective_product", "product_damaged", "poor_quality", "not_as_described"}
        sent_label = "negative" if reason_code in neg_reasons else "neutral"
        sent_score = Decimal("-0.7400") if sent_label == "negative" else Decimal("-0.1200")
        db.add(
            CustomerFeedback(
                return_request_id=req.id,
                customer_id=order.customer_id,
                product_id=prod.id,
                feedback_text=fb_text,
                sentiment_label=sent_label,
                sentiment_score=sent_score,
                complaint_category=reason.category_group,
                channel="return_portal",
                is_synthetic=True,
            )
        )
        counts["feedback"] += 1

    db.commit()
    return counts
