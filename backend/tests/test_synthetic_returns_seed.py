"""Tests for synthetic return operations, QC, shipments, and feedback seeding."""

from sqlalchemy.orm import Session

from app.seeds.catalog_orders_seed import (
    seed_catalog_and_warehouses,
    seed_customers_and_orders,
    seed_users_and_policies,
)
from app.seeds.returns_ops_seed import seed_returns_operations_and_feedback


def test_synthetic_returns_and_ops_seeder(db_session: Session) -> None:
    users = seed_users_and_policies(db_session)
    catalog = seed_catalog_and_warehouses(db_session)
    seed_customers_and_orders(
        db_session,
        products=catalog["products"],  # type: ignore[arg-type]
        warehouses=catalog["warehouses"],  # type: ignore[arg-type]
        num_customers=40,
        num_orders=140,
        days_back=90,
    )
    summary = seed_returns_operations_and_feedback(
        db_session,
        users=users,
        warehouses=catalog["warehouses"],  # type: ignore[arg-type]
    )
    assert summary["returns"] >= 15
    assert summary["shipments"] == summary["returns"]
    assert summary["feedback"] == summary["returns"]
    assert summary["inspections"] >= 5
