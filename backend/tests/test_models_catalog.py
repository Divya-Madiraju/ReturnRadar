"""Tests for catalog, supplier, warehouse, and inventory ORM models."""

from app.core.database import Base
from app.models.catalog import Brand, Inventory, Product, Warehouse


def test_catalog_tables_registered() -> None:
    expected = {
        "product_categories",
        "brands",
        "suppliers",
        "products",
        "warehouses",
        "inventory",
    }
    assert expected <= set(Base.metadata.tables.keys())


def test_catalog_constraints_and_foreign_keys() -> None:
    product_fks = {fk.column.table.name for fk in Product.__table__.foreign_keys}
    assert product_fks == {"product_categories", "brands", "suppliers"}

    inv_constraints = {c.name for c in Inventory.__table__.constraints}
    assert "uq_inventory_product_warehouse" in inv_constraints
    assert Brand.__table__.c.slug.unique is True
    assert Warehouse.__table__.c.code.unique is True
