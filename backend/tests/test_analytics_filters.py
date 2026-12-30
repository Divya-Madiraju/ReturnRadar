"""Tests for global BI analytics filter builder and filter metadata API."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.catalog import Product
from app.models.orders import Order, OrderItem
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.seeds.run_seed import run_full_synthetic_seed
from app.services.analytics_filters import apply_order_filters, apply_return_filters


def test_global_analytics_filters_and_options_endpoint(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=30, num_orders=120, days_back=60)

    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    opts = client.get("/api/v1/analytics/filters", headers=headers)
    assert opts.status_code == 200
    body = opts.json()
    assert len(body["categories"]) == 6
    assert len(body["suppliers"]) == 6
    assert len(body["products"]) == 30
    assert len(body["reasons"]) == 14
    assert len(body["statuses"]) == 10
    assert len(body["channels"]) >= 1

    # Verify SQL filter builder narrows order and return counts accurately
    all_orders = db_session.scalar(select(func.count(Order.id)))
    f_channel = AnalyticsFilterParams(sales_channel="web_store")
    filtered_order_stmt = apply_order_filters(
        select(func.count(Order.id)).select_from(Order).join(OrderItem).join(Product),
        f_channel,
    )
    web_count = db_session.scalar(filtered_order_stmt) or 0
    assert 0 < web_count <= (all_orders or 0)

    f_reason = AnalyticsFilterParams(
        date_from=date(2020, 1, 1),
        date_to=date(2030, 1, 1),
        reason_code="wrong_size",
    )
    ret_stmt = apply_return_filters(
        select(func.count(ReturnItem.id))
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id),
        f_reason,
    )
    wrong_size_count = db_session.scalar(ret_stmt) or 0
    assert wrong_size_count >= 1
