"""Tests verifying idempotent full synthetic seeding across repeated runs."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.orders import Order
from app.models.returns import ReturnRequest
from app.seeds.run_seed import run_full_synthetic_seed


def test_full_synthetic_seed_is_idempotent(db_session: Session) -> None:
    first = run_full_synthetic_seed(db_session, num_customers=30, num_orders=120, days_back=60)
    assert first["orders"] == 120
    assert first["returns"] >= 10

    order_count_1 = db_session.scalar(select(func.count(Order.id)))
    return_count_1 = db_session.scalar(select(func.count(ReturnRequest.id)))

    # Second run must not duplicate orders or returns
    run_full_synthetic_seed(db_session, num_customers=30, num_orders=120, days_back=60)
    order_count_2 = db_session.scalar(select(func.count(Order.id)))
    return_count_2 = db_session.scalar(select(func.count(ReturnRequest.id)))
    assert order_count_1 == order_count_2
    assert return_count_1 == return_count_2
