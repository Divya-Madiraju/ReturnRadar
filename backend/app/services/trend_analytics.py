"""Module 7: Temporal, seasonal, festival, and product-launch return trend analytics."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Product, ProductCategory
from app.models.orders import Order, OrderItem
from app.models.returns import ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_order_filters, apply_return_filters


def _bucket_key(dt: datetime, granularity: str) -> str:
    utc_dt = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    if granularity == "daily":
        return utc_dt.strftime("%Y-%m-%d")
    if granularity == "weekly":
        iso = utc_dt.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return utc_dt.strftime("%Y-%m")


def compute_trend_analytics(
    db: Session,
    *,
    filters: AnalyticsFilterParams | None = None,
    granularity: str = "monthly",
) -> dict[str, Any]:
    """Compute daily/weekly/monthly return trends, seasonality, and launch cohorts."""
    f = filters or AnalyticsFilterParams()

    ord_stmt = (
        select(
            Order.order_date,
            OrderItem.quantity,
            OrderItem.line_total,
            ProductCategory.name.label("category_name"),
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
    )
    ord_stmt = apply_order_filters(ord_stmt, f)
    ord_rows = db.execute(ord_stmt).all()

    ret_stmt = (
        select(
            ReturnRequest.requested_at,
            ReturnItem.quantity,
            ReturnItem.unit_price,
            Product.launch_date,
            ProductCategory.name.label("category_name"),
            ReturnReason.name.label("reason_name"),
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ProductCategory, Product.category_id == ProductCategory.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    ret_stmt = apply_return_filters(ret_stmt, f)
    ret_rows = db.execute(ret_stmt).all()

    ord_buckets: dict[str, int] = defaultdict(int)
    ret_buckets: dict[str, int] = defaultdict(int)
    ret_val_buckets: dict[str, float] = defaultdict(float)
    weekday_returns: dict[str, int] = defaultdict(int)
    cat_monthly: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    festival_returns = 0
    non_festival_returns = 0
    launch_window_returns = 0
    post_launch_returns = 0

    now = datetime.now(UTC)
    cut_30 = now - timedelta(days=30)
    cut_60 = now - timedelta(days=60)
    curr_30_ord = 0
    prev_30_ord = 0
    curr_30_ret = 0
    prev_30_ret = 0

    for row in ord_rows:
        dt = row.order_date if row.order_date.tzinfo else row.order_date.replace(tzinfo=UTC)
        q = int(row.quantity)
        ord_buckets[_bucket_key(dt, granularity)] += q
        if dt >= cut_30:
            curr_30_ord += q
        elif dt >= cut_60:
            prev_30_ord += q

    for row in ret_rows:
        dt = row.requested_at if row.requested_at.tzinfo else row.requested_at.replace(tzinfo=UTC)
        q = int(row.quantity)
        b_key = _bucket_key(dt, granularity)
        ret_buckets[b_key] += q
        ret_val_buckets[b_key] += float(row.unit_price) * q
        weekday_returns[dt.strftime("%A")] += q
        cat_monthly[dt.strftime("%Y-%m")][row.category_name] += q

        if dt.month in {11, 12}:
            festival_returns += q
        else:
            non_festival_returns += q

        if row.launch_date is not None:
            days_since_launch = (dt.date() - row.launch_date).days
            if 0 <= days_since_launch <= 60:
                launch_window_returns += q
            else:
                post_launch_returns += q

        if dt >= cut_30:
            curr_30_ret += q
        elif dt >= cut_60:
            prev_30_ret += q

    all_keys = sorted(set(ord_buckets.keys()) | set(ret_buckets.keys()))
    series = []
    for k in all_keys:
        s_q = ord_buckets.get(k, 0)
        r_q = ret_buckets.get(k, 0)
        series.append(
            {
                "period": k,
                "sold_units": s_q,
                "returned_units": r_q,
                "return_rate_pct": round((r_q / s_q * 100.0) if s_q > 0 else 0.0, 2),
                "returned_value": round(ret_val_buckets.get(k, 0.0), 2),
            }
        )

    curr_rate = round((curr_30_ret / curr_30_ord * 100.0) if curr_30_ord > 0 else 0.0, 2)
    prev_rate = round((prev_30_ret / prev_30_ord * 100.0) if prev_30_ord > 0 else 0.0, 2)

    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    weekday_pattern = [
        {"day": day, "returned_units": weekday_returns.get(day, 0)} for day in weekday_order
    ]

    category_trends = [
        {"month": m, "categories": dict(c_map)} for m, c_map in sorted(cat_monthly.items())
    ]

    return {
        "granularity": granularity,
        "series": series,
        "weekday_seasonality": weekday_pattern,
        "festival_comparison": {
            "peak_holiday_months_returns": festival_returns,
            "regular_months_returns": non_festival_returns,
        },
        "launch_cohort_analysis": {
            "first_60_days_returns": launch_window_returns,
            "mature_sku_returns": post_launch_returns,
        },
        "period_comparison": {
            "current_30d_returned": curr_30_ret,
            "prior_30d_returned": prev_30_ret,
            "current_30d_return_rate_pct": curr_rate,
            "prior_30d_return_rate_pct": prev_rate,
            "rate_delta_pct": round(curr_rate - prev_rate, 2),
        },
        "category_trends": category_trends,
    }
