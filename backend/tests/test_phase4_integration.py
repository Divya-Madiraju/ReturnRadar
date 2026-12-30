"""Cross-module integration verification across Phases 3 & 4 analytics and operations."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_cross_module_analytics_consistency(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=45, num_orders=220, days_back=150)

    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    overview = client.get("/api/v1/dashboard/overview", headers=headers).json()
    reasons = client.get("/api/v1/analytics/reasons", headers=headers).json()
    products = client.get("/api/v1/analytics/products", headers=headers).json()
    suppliers = client.get("/api/v1/analytics/suppliers", headers=headers).json()
    financials = client.get("/api/v1/analytics/financials", headers=headers).json()
    inspections = client.get("/api/v1/inspections", headers=headers).json()
    logistics = client.get("/api/v1/logistics", headers=headers).json()

    assert overview["kpis"]["total_orders"] == 220
    assert overview["kpis"]["total_returned_products"] == reasons["total_returned_units"]
    assert (
        overview["kpis"]["highest_return_product"]
        == products["highest_return_products"][0]["name"]
    )
    assert len(suppliers["suppliers"]) == 6
    assert (
        financials["summary"]["total_returned_product_value"]
        == overview["charts"]["financial_impact"]["gross_returned_value"]
    )
    assert inspections["summary"]["total_inspections"] >= 5
    assert logistics["summary"]["total_shipments"] == overview["kpis"]["total_returned_orders"]
