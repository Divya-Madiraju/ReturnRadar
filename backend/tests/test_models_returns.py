"""Tests for return lifecycle, reason, refund, replacement, and exchange ORM models."""

from app.core.database import Base
from app.models.returns import RETURN_STATUSES, Refund, ReturnItem, ReturnRequest


def test_return_tables_registered() -> None:
    expected = {
        "return_reasons",
        "return_requests",
        "return_items",
        "refunds",
        "replacements",
        "exchanges",
    }
    assert expected <= set(Base.metadata.tables.keys())


def test_return_statuses_and_constraints() -> None:
    assert len(RETURN_STATUSES) == 10
    assert "Inspection Pending" in RETURN_STATUSES
    assert "Completed" in RETURN_STATUSES

    req_fks = {fk.column.table.name for fk in ReturnRequest.__table__.foreign_keys}
    assert req_fks == {"orders", "customers", "return_reasons", "users"}

    item_indexes = {ix.name for ix in ReturnItem.__table__.indexes}
    assert "ix_return_items_product_reason" in item_indexes
    assert Refund.__table__.c.reference_number.unique is True
