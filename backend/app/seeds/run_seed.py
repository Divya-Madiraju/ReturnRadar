"""Idempotent full synthetic enterprise dataset runner (`python -m app.seeds.run_seed`)."""

import argparse
from typing import cast

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.catalog import Product, Warehouse
from app.seeds.catalog_orders_seed import (
    seed_catalog_and_warehouses,
    seed_customers_and_orders,
    seed_users_and_policies,
)
from app.seeds.returns_ops_seed import seed_returns_operations_and_feedback


def run_full_synthetic_seed(
    db: Session,
    *,
    num_customers: int = 160,
    num_orders: int = 750,
    days_back: int = 180,
) -> dict[str, int]:
    """Execute complete deterministic synthetic seeding across all ReturnRadar domains."""
    users = seed_users_and_policies(db)
    catalog = seed_catalog_and_warehouses(db)
    products = cast(list[Product], catalog["products"])
    warehouses = cast(list[Warehouse], catalog["warehouses"])

    customers, orders = seed_customers_and_orders(
        db,
        products=products,
        warehouses=warehouses,
        num_customers=num_customers,
        num_orders=num_orders,
        days_back=days_back,
    )
    ops_summary = seed_returns_operations_and_feedback(
        db,
        users=users,
        warehouses=warehouses,
    )
    return {
        "users": len(users),
        "products": len(products),
        "warehouses": len(warehouses),
        "customers": len(customers),
        "orders": len(orders),
        **ops_summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed ReturnRadar synthetic dataset")
    parser.add_argument("--customers", type=int, default=160)
    parser.add_argument("--orders", type=int, default=750)
    parser.add_argument("--days", type=int, default=180)
    args = parser.parse_args()

    settings = get_settings()
    with SessionLocal() as db:
        summary = run_full_synthetic_seed(
            db,
            num_customers=args.customers,
            num_orders=args.orders,
            days_back=args.days,
        )
    print(f"[{settings.synthetic_data_label}] Seed complete: {summary}")


if __name__ == "__main__":
    main()
