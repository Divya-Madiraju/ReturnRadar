"""Tests verifying all intelligence, feedback, and complete 34-table metadata coverage."""

import app.models  # noqa: F401
from app.core.database import Base


def test_all_required_tables_registered() -> None:
    expected = {
        "users",
        "roles",
        "permissions",
        "role_permissions",
        "audit_logs",
        "customers",
        "products",
        "product_categories",
        "brands",
        "suppliers",
        "orders",
        "order_items",
        "return_requests",
        "return_items",
        "return_reasons",
        "refunds",
        "replacements",
        "exchanges",
        "product_inspections",
        "product_defects",
        "return_shipments",
        "warehouses",
        "inventory",
        "customer_feedback",
        "product_reviews",
        "return_policies",
        "policy_versions",
        "policy_violations",
        "ml_predictions",
        "forecasting_results",
        "anomaly_records",
        "risk_assessments",
        "recommendations",
        "notifications",
        "workflow_executions",
    }
    registered = set(Base.metadata.tables.keys())
    assert expected <= registered
