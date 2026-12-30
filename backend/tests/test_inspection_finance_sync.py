"""Tests verifying QC inspection disposition values flow into financial analytics."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.catalog import Brand, Product, ProductCategory, Supplier
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import ReturnItem, ReturnRequest
from app.schemas.operations import InspectionCreate
from app.services.financial_analytics import compute_financial_analytics
from app.services.inspection_service import create_inspection
from app.services.reason_taxonomy_service import ensure_default_return_reasons


def test_qc_inspection_updates_financial_recovery_by_disposition(
    db_session: Session, admin_user: User
) -> None:
    reasons = ensure_default_return_reasons(db_session)
    cat = ProductCategory(name="SyncCat", slug="synccat")
    brand = Brand(name="SyncBrand", slug="syncbrand")
    sup = Supplier(code="SUP-SYNC", name="SyncSup")
    cust = Customer(external_ref="C-SYNC", email="sync@example.com", full_name="Sync Buyer")
    db_session.add_all([cat, brand, sup, cust])
    db_session.flush()

    prod = Product(
        sku="SYNC-1",
        name="Sync Device",
        category_id=cat.id,
        brand_id=brand.id,
        supplier_id=sup.id,
        unit_price=Decimal("100.00"),
        unit_cost=Decimal("40.00"),
    )
    db_session.add(prod)
    db_session.flush()

    now = datetime.now(UTC)
    order = Order(
        order_number="ORD-SYNC-1",
        customer_id=cust.id,
        order_date=now - timedelta(days=3),
        total_amount=Decimal("100.00"),
    )
    oi = OrderItem(
        order=order,
        product_id=prod.id,
        quantity=1,
        unit_price=Decimal("100.00"),
        line_total=Decimal("100.00"),
    )
    db_session.add_all([order, oi])
    db_session.flush()

    ret = ReturnRequest(
        return_number="RR-SYNC-1",
        order_id=order.id,
        customer_id=cust.id,
        primary_reason_id=reasons["changed_mind"].id,
        status="Inspection Pending",
        resolution_type="refund",
        requested_at=now,
    )
    ri = ReturnItem(
        return_request=ret,
        order_item_id=oi.id,
        product_id=prod.id,
        reason_id=reasons["changed_mind"].id,
        quantity=1,
        unit_price=Decimal("100.00"),
        recovery_value=Decimal("0.00"),
    )
    db_session.add_all([ret, ri])
    db_session.commit()

    before = compute_financial_analytics(db_session)
    assert before["summary"]["recoverable_inventory_value"] == 0.0

    create_inspection(
        db_session,
        payload=InspectionCreate(
            return_request_id=ret.id,
            return_item_id=ri.id,
            condition_grade="like_new",
            qc_decision="restock",
            notes="Verified seal intact",
        ),
        actor=admin_user,
    )

    after = compute_financial_analytics(db_session)
    assert after["summary"]["recoverable_inventory_value"] == 92.0
    assert after["recovery_by_disposition"]["restock"] == 92.0
    assert after["summary"]["net_economic_impact"] < before["summary"]["net_economic_impact"]
