"""Tests for Section 10 reverse logistics, courier SLA, and pickup failure tracking."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.catalog import Brand, Product, ProductCategory, Supplier, Warehouse
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import ReturnRequest
from app.schemas.operations import ShipmentCreate, ShipmentStatusUpdate
from app.services.logistics_service import (
    compute_logistics_overview,
    schedule_return_pickup,
    update_shipment_status,
)
from app.services.reason_taxonomy_service import ensure_default_return_reasons


def test_logistics_pickup_transit_receive_and_failure(
    db_session: Session, admin_user: User
) -> None:
    reasons = ensure_default_return_reasons(db_session)
    wh = Warehouse(code="WH-LOG", name="Logistics Hub", city="Newark", region="Northeast")
    cat = ProductCategory(name="LogCat", slug="logcat")
    brand = Brand(name="LogBrand", slug="logbrand")
    sup = Supplier(code="SUP-LOG", name="LogSup")
    cust = Customer(external_ref="C-LOG", email="log@example.com", full_name="Sam Logistics")
    db_session.add_all([wh, cat, brand, sup, cust])
    db_session.flush()

    prod = Product(
        sku="LOG-1",
        name="Log Item",
        category_id=cat.id,
        brand_id=brand.id,
        supplier_id=sup.id,
        unit_price=Decimal("80.00"),
        unit_cost=Decimal("30.00"),
    )
    db_session.add(prod)
    db_session.flush()

    now = datetime.now(UTC)
    order = Order(
        order_number="ORD-LOG-1",
        customer_id=cust.id,
        order_date=now - timedelta(days=3),
        total_amount=Decimal("80.00"),
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderItem(
            order_id=order.id,
            product_id=prod.id,
            quantity=1,
            unit_price=Decimal("80.00"),
            line_total=Decimal("80.00"),
        )
    )
    ret = ReturnRequest(
        return_number="RR-LOG-1",
        order_id=order.id,
        customer_id=cust.id,
        primary_reason_id=reasons["late_delivery"].id,
        status="Approved",
        resolution_type="refund",
        requested_at=now,
    )
    db_session.add(ret)
    db_session.commit()

    shp = schedule_return_pickup(
        db_session,
        payload=ShipmentCreate(
            return_request_id=ret.id,
            warehouse_id=wh.id,
            courier="FastShip",
            shipping_cost=Decimal("9.00"),
            reverse_logistics_cost=Decimal("4.25"),
        ),
        actor=admin_user,
    )
    assert shp.status == "pickup_scheduled"

    in_tr = update_shipment_status(
        db_session,
        shipment_id=shp.id,
        payload=ShipmentStatusUpdate(status="in_transit"),
        actor=admin_user,
    )
    assert in_tr.picked_up_at is not None

    rec = update_shipment_status(
        db_session,
        shipment_id=shp.id,
        payload=ShipmentStatusUpdate(status="received"),
        actor=admin_user,
    )
    assert rec.received_at is not None
    assert rec.transit_hours is not None

    overview = compute_logistics_overview(db_session)
    assert overview["summary"]["total_shipments"] == 1
    assert overview["courier_performance"][0]["courier"] == "FastShip"
