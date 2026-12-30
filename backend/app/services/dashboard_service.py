"""Section 6: Centralized Return Intelligence Overview BI Dashboard service."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.ml.forecasting_engine import generate_return_forecast
from app.models.auth import User
from app.models.catalog import Product
from app.models.intelligence import ForecastingResult
from app.models.orders import Order, OrderItem
from app.models.returns import Refund, ReturnItem, ReturnReason, ReturnRequest
from app.schemas.analytics import AnalyticsFilterParams
from app.services.analytics_filters import apply_order_filters, apply_return_filters
from app.services.customer_intelligence import compute_customer_intelligence
from app.services.product_analytics import compute_product_analytics
from app.services.reason_analytics import compute_reason_analytics
from app.services.supplier_analytics import compute_supplier_analytics
from app.services.trend_analytics import compute_trend_analytics


def compute_overview_dashboard(
    db: Session,
    *,
    viewer: User | None = None,
    filters: AnalyticsFilterParams | None = None,
) -> dict[str, Any]:
    """Compute all 10 live BI KPIs and synchronized visualization payloads from DB records."""
    f = filters or AnalyticsFilterParams()

    ord_stmt = (
        select(
            func.count(distinct(Order.id)).label("order_count"),
            func.coalesce(func.sum(OrderItem.quantity), 0).label("sold_units"),
            func.coalesce(func.sum(OrderItem.line_total), 0).label("gross_revenue"),
        )
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .join(Product, OrderItem.product_id == Product.id)
    )
    ord_stmt = apply_order_filters(ord_stmt, f)
    ord_row = db.execute(ord_stmt).one()
    total_orders = int(ord_row.order_count or 0)

    ret_stmt = (
        select(
            func.count(distinct(ReturnRequest.id)).label("returned_orders"),
            func.coalesce(func.sum(ReturnItem.quantity), 0).label("returned_products"),
            func.coalesce(func.sum(ReturnItem.unit_price * ReturnItem.quantity), 0).label(
                "gross_returned_value"
            ),
            func.coalesce(func.sum(ReturnItem.recovery_value), 0).label("recovery_value"),
            func.coalesce(func.sum(ReturnItem.processing_cost), 0).label("processing_cost"),
            func.avg(ReturnRequest.processing_hours).label("avg_processing_hours"),
        )
        .select_from(ReturnItem)
        .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    ret_stmt = apply_return_filters(ret_stmt, f)
    ret_row = db.execute(ret_stmt).one()

    returned_orders = int(ret_row.returned_orders or 0)
    returned_products = int(ret_row.returned_products or 0)
    overall_return_rate = round(
        (returned_orders / total_orders * 100.0) if total_orders > 0 else 0.0, 2
    )
    avg_proc_hours = round(float(ret_row.avg_processing_hours or 0.0), 1)

    refund_stmt = (
        select(func.coalesce(func.sum(Refund.amount), 0))
        .select_from(Refund)
        .join(ReturnRequest, Refund.return_request_id == ReturnRequest.id)
        .join(Order, ReturnRequest.order_id == Order.id)
        .join(ReturnItem, ReturnRequest.id == ReturnItem.return_request_id)
        .join(Product, ReturnItem.product_id == Product.id)
        .join(ReturnReason, ReturnItem.reason_id == ReturnReason.id)
    )
    refund_stmt = apply_return_filters(refund_stmt, f)
    refund_expenditure = round(float(db.scalar(refund_stmt) or 0.0), 2)

    reasons_data = compute_reason_analytics(db, f)
    products_data = compute_product_analytics(db, f)
    suppliers_data = compute_supplier_analytics(db, f)
    customers_data = compute_customer_intelligence(db, viewer=viewer, filters=f)
    trends_data = compute_trend_analytics(db, filters=f, granularity="monthly")

    most_returned_category = (
        products_data["category_comparisons"][0]["category"]
        if products_data["category_comparisons"]
        else "N/A"
    )
    highest_return_product = (
        products_data["highest_return_products"][0]["name"]
        if products_data["highest_return_products"]
        else "N/A"
    )
    most_common_reason = (
        reasons_data["distribution"][0]["reason_name"]
        if reasons_data["distribution"]
        else "N/A"
    )

    # Predicted next-30d return volume from stored forecasts or recent 30d run rate
    today = datetime.now(UTC).date()
    future_rows = db.scalars(
        select(ForecastingResult)
        .where(
            ForecastingResult.scope_type == "global",
            ForecastingResult.forecast_date >= today,
            ForecastingResult.forecast_date <= today + timedelta(days=30),
        )
    ).all()
    if future_rows:
        predicted_volume = round(sum(float(r.predicted_returns) for r in future_rows), 1)
    else:
        recent_30 = trends_data["period_comparison"]["current_30d_returned"]
        predicted_volume = round(float(recent_30) * 1.04, 1)

    fc_monthly = generate_return_forecast(db, granularity="monthly", horizon=3, persist=False)

    gross_ret_val = round(float(ret_row.gross_returned_value or 0.0), 2)
    rec_val = round(float(ret_row.recovery_value or 0.0), 2)
    proc_cost = round(float(ret_row.processing_cost or 0.0), 2)
    net_impact = round(max(0.0, gross_ret_val + proc_cost - rec_val), 2)

    return {
        "kpis": {
            "total_orders": total_orders,
            "total_returned_orders": returned_orders,
            "total_returned_products": returned_products,
            "overall_return_rate_pct": overall_return_rate,
            "refund_expenditure": refund_expenditure,
            "avg_processing_time_hours": avg_proc_hours,
            "most_returned_category": most_returned_category,
            "highest_return_product": highest_return_product,
            "most_common_return_reason": most_common_reason,
            "predicted_return_volume_30d": predicted_volume,
        },
        "charts": {
            "return_rate_trend": trends_data["series"],
            "reason_distribution": reasons_data["distribution"],
            "product_comparison": products_data["highest_return_products"][:8],
            "category_analysis": products_data["category_comparisons"],
            "supplier_performance": suppliers_data["suppliers"],
            "customer_segmentation": customers_data["segmentation"],
            "financial_impact": {
                "gross_returned_value": gross_ret_val,
                "refund_expenditure": refund_expenditure,
                "recoverable_inventory_value": rec_val,
                "processing_cost": proc_cost,
                "net_economic_impact": net_impact,
            },
            "actual_vs_predicted": fc_monthly["actual_vs_predicted"],
        },
    }
