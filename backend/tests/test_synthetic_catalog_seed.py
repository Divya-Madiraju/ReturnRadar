"""Tests for synthetic catalog, customer, and order seeding."""

from sqlalchemy.orm import Session

from app.seeds.catalog_orders_seed import (
    seed_catalog_and_warehouses,
    seed_customers_and_orders,
    seed_users_and_policies,
)


def test_synthetic_catalog_and_order_seeder(db_session: Session) -> None:
    users = seed_users_and_policies(db_session)
    assert {"admin", "analyst", "return_manager"} <= set(users.keys())

    catalog = seed_catalog_and_warehouses(db_session)
    products = catalog["products"]
    warehouses = catalog["warehouses"]
    assert len(products) == 30  # type: ignore[arg-type]
    assert len(warehouses) == 4  # type: ignore[arg-type]

    customers, orders = seed_customers_and_orders(
        db_session,
        products=products,  # type: ignore[arg-type]
        warehouses=warehouses,  # type: ignore[arg-type]
        num_customers=30,
        num_orders=90,
        days_back=90,
    )
    assert len(customers) == 30
    assert len(orders) == 90
    assert all(c.is_synthetic for c in customers)
    assert all(o.is_synthetic for o in orders)
