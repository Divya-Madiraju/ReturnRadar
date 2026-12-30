"""Unit tests for Module 11 explainable fraud risk detection & non-punitive guardrails."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.ml.fraud_risk_engine import (
    NON_PUNITIVE_NOTICE,
    list_risk_assessments,
    run_fraud_risk_scan,
)
from app.models.catalog import Brand, Product, ProductCategory, Supplier
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import Refund, Replacement, ReturnItem, ReturnReason, ReturnRequest
from app.seeds.run_seed import run_full_synthetic_seed


def test_fraud_risk_engine_signals_and_pii_masking(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=35, num_orders=180, days_back=120)

    # Inject a concentrated multi-signal synthetic customer test case
    cat = db_session.query(ProductCategory).first()
    brand = db_session.query(Brand).first()
    sup = db_session.query(Supplier).first()
    reason = db_session.query(ReturnReason).first()
    assert cat and brand and sup and reason

    prod = db_session.query(Product).first()
    assert prod is not None

    cust = Customer(
        external_ref=f"SYNTH-RISK-{uuid.uuid4().hex[:6]}",
        email="riskpattern@synthetic.test",
        full_name="Jordan Synthetic Risk",
        phone="555-019-4821",
        region="North America",
        segment="vip",
        is_synthetic=True,
    )
    db_session.add(cust)
    db_session.flush()

    now = datetime.now(UTC)
    for i in range(4):
        order = Order(
            order_number=f"SYN-ORD-RSK-{i}-{uuid.uuid4().hex[:4]}",
            customer_id=cust.id,
            sales_channel="web_store" if i < 2 else "mobile_app",
            shipping_carrier="FastShip",
            order_date=now - timedelta(days=20 - i * 4),
            delivered_at=now - timedelta(days=18 - i * 4),
            delivery_duration_days=2,
            total_amount=Decimal("240.00"),
            status="delivered",
            payment_method="card" if i % 2 == 0 else "wallet",
            is_synthetic=True,
        )
        db_session.add(order)
        db_session.flush()

        o_item = OrderItem(
            order_id=order.id,
            product_id=prod.id,
            quantity=1,
            unit_price=Decimal("240.00"),
            line_total=Decimal("240.00"),
        )
        db_session.add(o_item)
        db_session.flush()

        req = ReturnRequest(
            return_number=f"SYN-RET-RSK-{i}-{uuid.uuid4().hex[:4]}",
            order_id=order.id,
            customer_id=cust.id,
            primary_reason_id=reason.id,
            status="Completed",
            resolution_type="replacement" if i < 2 else "refund",
            requested_at=now - timedelta(days=17 - i * 4),
            policy_eligible=False if i >= 2 else True,
            policy_override_reason="manual override" if i >= 2 else None,
            is_synthetic=True,
        )
        db_session.add(req)
        db_session.flush()

        db_session.add(
            ReturnItem(
                return_request_id=req.id,
                order_item_id=o_item.id,
                product_id=prod.id,
                reason_id=reason.id,
                quantity=1,
                unit_price=Decimal("240.00"),
                condition_reported="opened",
            )
        )
        db_session.add(
            Refund(
                return_request_id=req.id,
                amount=Decimal("240.00"),
                status="processed",
                processed_at=now - timedelta(days=15 - i * 4),
                reference_number=f"REF-RSK-{uuid.uuid4().hex[:8]}",
            )
        )
        if i < 2:
            db_session.add(
                Replacement(
                    return_request_id=req.id,
                    original_product_id=prod.id,
                    replacement_product_id=prod.id,
                    quantity=1,
                    fulfillment_cost=Decimal("12.00"),
                    status="shipped",
                )
            )
    db_session.commit()

    scan = run_fraud_risk_scan(db_session)
    assert scan["assessments_flagged"] >= 1

    # Masked view (no customers:pii_read)
    masked = list_risk_assessments(db_session, subject_type="customer", user_permissions=set())
    target = next((r for r in masked if r["subject_id"] == str(cust.id)), None)
    assert target is not None
    assert target["risk_score"] >= 65.0
    assert target["risk_tier"] == "high"
    assert target["investigation_status"] == "pending_review"
    assert NON_PUNITIVE_NOTICE in target["explanation"]
    assert target["subject"]["email"].startswith("ri***@")
    assert target["subject"]["phone"] == "***-***-4821"
    signal_names = {s["signal"] for s in target["signals"]}
    assert {
        "unusual_return_frequency",
        "repeated_high_value_returns",
        "duplicate_return_requests",
        "repeated_replacement_requests",
    }.issubset(signal_names)

    # Unmasked view (with customers:pii_read)
    unmasked = list_risk_assessments(
        db_session, subject_type="customer", user_permissions={"customers:pii_read"}
    )
    target_u = next(r for r in unmasked if r["subject_id"] == str(cust.id))
    assert target_u["subject"]["email"] == "riskpattern@synthetic.test"
