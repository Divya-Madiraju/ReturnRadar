"""API integration tests for /api/v1/feedback sentiment analytics and submission endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.catalog import Product
from app.models.orders import Customer
from app.seeds.run_seed import run_full_synthetic_seed


def test_feedback_analytics_submission_and_nlp_endpoints(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=180, days_back=120)

    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    inspector_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "inspector@returnradar.io", "password": "InspectPass#2026"},
    ).json()["access_token"]

    ad_headers = {"Authorization": f"Bearer {admin_tok}"}
    ins_headers = {"Authorization": f"Bearer {inspector_tok}"}

    # Inspector lacks ml:run for /reclassify
    assert client.post("/api/v1/feedback/reclassify", headers=ins_headers).status_code == 403

    scored = client.post(
        "/api/v1/feedback/score",
        headers=ad_headers,
        json={"text": "Shattered vase arrived in crushed outer packaging carton.", "rating": 1},
    )
    assert scored.status_code == 200
    assert scored.json()["sentiment_label"] == "negative"
    assert scored.json()["complaint_category"] == "packaging_damage"

    cust = db_session.query(Customer).first()
    prod = db_session.query(Product).first()
    assert cust and prod

    created = client.post(
        "/api/v1/feedback",
        headers=ad_headers,
        json={
            "customer_id": str(cust.id),
            "product_id": str(prod.id),
            "feedback_text": "Size fit was too tight across waist; sizing chart needed.",
            "channel": "web_chat",
        },
    )
    assert created.status_code == 201
    assert created.json()["complaint_category"] == "sizing_fit"

    analytics = client.get(
        "/api/v1/feedback?complaint_category=sizing_fit", headers=ad_headers
    )
    assert analytics.status_code == 200
    body = analytics.json()
    assert body["summary"]["total_feedback"] >= 1
    assert all(it["complaint_category"] == "sizing_fit" for it in body["feedback_items"])

    reclass = client.post("/api/v1/feedback/reclassify", headers=ad_headers)
    assert reclass.status_code == 200
    assert reclass.json()["feedback_reclassified"] >= 1
