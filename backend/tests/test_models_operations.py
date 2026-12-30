"""Tests for return policies, inspections, defects, and reverse logistics ORM models."""

from app.core.database import Base
from app.models.operations import (
    PolicyVersion,
    ProductDefect,
    ProductInspection,
    ReturnShipment,
)


def test_operations_tables_registered() -> None:
    expected = {
        "return_policies",
        "policy_versions",
        "policy_violations",
        "product_inspections",
        "product_defects",
        "return_shipments",
    }
    assert expected <= set(Base.metadata.tables.keys())


def test_operations_constraints_and_indexes() -> None:
    pv_constraints = {c.name for c in PolicyVersion.__table__.constraints}
    assert "uq_policy_version_num" in pv_constraints

    insp_indexes = {ix.name for ix in ProductInspection.__table__.indexes}
    assert "ix_inspections_grade_decision" in insp_indexes

    defect_indexes = {ix.name for ix in ProductDefect.__table__.indexes}
    assert "ix_product_defects_sup_batch" in defect_indexes
    assert ReturnShipment.__table__.c.tracking_number.unique is True
