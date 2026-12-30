"""Tests for secure file upload validation, magic bytes, and return attachments."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import DomainValidationError
from app.models.auth import User
from app.services.upload_service import store_verified_upload


def test_store_verified_upload_rejects_bad_magic_and_extensions(tmp_path: Path) -> None:
    valid_png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    saved = store_verified_upload(
        filename="../../evidence.png",
        content_type="image/png",
        content=valid_png,
        subdir="test_ret",
        base_dir=tmp_path,
    )
    assert saved["original_filename"] == "evidence.png"
    assert (tmp_path / saved["stored_path"]).exists()

    with pytest.raises(DomainValidationError):
        store_verified_upload(
            filename="payload.exe",
            content_type="application/octet-stream",
            content=b"MZ1234",
            base_dir=tmp_path,
        )

    with pytest.raises(DomainValidationError):
        store_verified_upload(
            filename="fake.png",
            content_type="image/png",
            content=b"not-a-real-png",
            base_dir=tmp_path,
        )


def test_return_document_upload_endpoint(
    client: TestClient, admin_user: User, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)

    token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@returnradar.io", "password": "AdminPass#2026"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    cat_id = client.post(
        "/api/v1/catalog/categories", headers=headers, json={"name": "Docs", "slug": "docs"}
    ).json()["id"]
    brand_id = client.post(
        "/api/v1/catalog/brands", headers=headers, json={"name": "DocB", "slug": "docb"}
    ).json()["id"]
    sup_id = client.post(
        "/api/v1/catalog/suppliers", headers=headers, json={"code": "SUP-DOC", "name": "Doc Sup"}
    ).json()["id"]
    prod_id = client.post(
        "/api/v1/catalog/products",
        headers=headers,
        json={
            "sku": "DOC-1",
            "name": "Doc Item",
            "category_id": cat_id,
            "brand_id": brand_id,
            "supplier_id": sup_id,
            "unit_price": "50.00",
            "unit_cost": "20.00",
        },
    ).json()["id"]
    cust_id = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"external_ref": "C-DOC", "email": "doc@example.com", "full_name": "Doc Buyer"},
    ).json()["id"]
    now = datetime.now(UTC)
    order = client.post(
        "/api/v1/orders",
        headers=headers,
        json={
            "order_number": "ORD-DOC-1",
            "customer_id": cust_id,
            "order_date": (now - timedelta(days=3)).isoformat(),
            "delivered_at": (now - timedelta(days=1)).isoformat(),
            "items": [{"product_id": prod_id, "quantity": 1}],
        },
    ).json()
    ret_id = client.post(
        "/api/v1/returns",
        headers=headers,
        json={
            "order_id": order["id"],
            "primary_reason_code": "product_damaged",
            "items": [
                {
                    "order_item_id": order["items"][0]["id"],
                    "reason_code": "product_damaged",
                    "quantity": 1,
                }
            ],
        },
    ).json()["id"]

    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n"
    up = client.post(
        f"/api/v1/returns/{ret_id}/documents",
        headers=headers,
        files={"file": ("damage_receipt.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 201
    assert up.json()["original_filename"] == "damage_receipt.pdf"

    listed = client.get(f"/api/v1/returns/{ret_id}/documents", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
