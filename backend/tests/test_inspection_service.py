"""Tests for Section 9 return QC inspection, defect logging, and recovery estimation."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.catalog import Brand, Product, ProductCategory, Supplier, Warehouse
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import ReturnItem, ReturnRequest
from app.schemas.operations import InspectionCreate
from app.services.inspection_service import create_inspection, list_defects, list_inspections
from app.services.reason_taxonomy_service import ensure_default_return_reasons


def test_qc_inspection_and_defect_logging(db_session: Session, admin_user: User) -> None:
    reasons = ensure_default_return_reasons(db_session)
    cat = ProductCategory(name="QC Cat", slug="qc-cat")
    brand = Brand(name="QC Brand", slug="qc-brand")
    sup = Supplier(code="SUP-QC", name="QC Supplier")
    wh = Warehouse(code="WH-QC", name="QC Warehouse", city="Austin", region="South")
    db_session.add_all([cat, brand, sup, wh])
    db_session.flush()

    prod = Product(
        sku="QC-SKU-1",
        name="QC Smartwatch",
        category_id=cat.id,
        brand_id=brand.id,
        supplier_id=sup.id,
        batch_code="B-QC-99",
        unit_price=Decimal("200.00"),
        unit_cost=Decimal("75.00"),
    )
    cust = Customer(
        external_ref="C-QC-1",
        email="qc@example.com",
        full_name="Taylor QC",
    )
    db_session.add_all([prod, cust])
    db_session.flush()

    now = datetime.now(UTC)
    order = Order(
        order_number="ORD-QC-1",
        customer_id=cust.id,
        order_date=now - timedelta(days=4),
        delivered_at=now - timedelta(days=2),
        total_amount=Decimal("200.00"),
    )
    oi = OrderItem(
        order=order,
        product_id=prod.id,
        quantity=1,
        unit_price=Decimal("200.00"),
        line_total=Decimal("200.00"),
    )
    db_session.add_all([order, oi])
    db_session.flush()

    ret = ReturnRequest(
        return_number="RR-QC-1",
        order_id=order.id,
        customer_id=cust.id,
        primary_reason_id=reasons["defective_product"].id,
        status="Inspection Pending",
        resolution_type="refund",
        requested_at=now - timedelta(days=1),
    )
    ri = ReturnItem(
        return_request=ret,
        order_item_id=oi.id,
        product_id=prod.id,
        reason_id=reasons["defective_product"].id,
        quantity=1,
        unit_price=Decimal("200.00"),
        condition_reported="damaged",
    )
    db_session.add_all([ret, ri])
    db_session.commit()

    insp = create_inspection(
        db_session,
        payload=InspectionCreate(
            return_request_id=ret.id,
            return_item_id=ri.id,
            condition_grade="repairable",
            qc_decision="repair",
            warehouse_id=wh.id,
            notes="Battery controller failed diagnostics",
            defect_code="BATT_FAIL",
            defect_severity="high",
            defect_description="Won't hold charge past 10 minutes",
        ),
        actor=admin_user,
    )
    assert insp.repair_eligible is True
    assert insp.recovery_estimate == Decimal("76.00")

    defects = list_defects(db_session)
    assert len(defects) == 1
    assert defects[0].defect_code == "BATT_FAIL"

    listed = list_inspections(db_session)
    assert listed["summary"]["total_inspections"] == 1
    assert listed["summary"]["pending_inspection_count"] == 1
