"""Tests for the 14-category return reason taxonomy and reason text classifier."""

from fastapi.testclient import TestClient

from app.models.auth import User
from app.services.reason_taxonomy_service import (
    DEFAULT_RETURN_REASONS,
    classify_reason_text,
)


def _admin_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_default_taxonomy_has_14_reasons() -> None:
    assert len(DEFAULT_RETURN_REASONS) == 14
    codes = {r["code"] for r in DEFAULT_RETURN_REASONS}
    assert {
        "product_damaged",
        "incorrect_product",
        "wrong_size",
        "wrong_color",
        "not_as_described",
        "poor_quality",
        "missing_accessories",
        "late_delivery",
        "duplicate_order",
        "changed_mind",
        "compatibility_issue",
        "defective_product",
        "packaging_issue",
        "other",
    } == codes


def test_reason_classifier_examples() -> None:
    r1 = classify_reason_text("The jacket size was too small and tight across shoulders")
    assert r1.reason_code == "wrong_size"
    assert r1.confidence >= 0.7

    r2 = classify_reason_text("Box crushed on arrival and missing charger cable")
    assert r2.reason_code in {"packaging_issue", "missing_accessories"}


def test_reasons_api_endpoints(client: TestClient, admin_user: User) -> None:
    headers = _admin_headers(client)
    resp = client.get("/api/v1/reasons", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 14

    cls_resp = client.post(
        "/api/v1/reasons/classify",
        headers=headers,
        json={"text": "Product is defective and dead on arrival"},
    )
    assert cls_resp.status_code == 200
    assert cls_resp.json()["reason_code"] == "defective_product"
