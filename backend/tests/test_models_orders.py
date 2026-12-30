"""Tests for customer, order, and order item ORM models."""

from app.core.database import Base
from app.models.orders import Customer, Order, OrderItem


def test_order_tables_registered() -> None:
    expected = {"customers", "orders", "order_items"}
    assert expected <= set(Base.metadata.tables.keys())


def test_order_relationships_and_indexes() -> None:
    order_fks = {fk.column.table.name for fk in Order.__table__.foreign_keys}
    assert order_fks == {"customers", "warehouses"}

    item_fks = {fk.column.table.name for fk in OrderItem.__table__.foreign_keys}
    assert item_fks == {"orders", "products"}

    order_indexes = {ix.name for ix in Order.__table__.indexes}
    assert {"ix_orders_customer_date", "ix_orders_channel_date"} <= order_indexes
    assert Customer.__table__.c.external_ref.unique is True
