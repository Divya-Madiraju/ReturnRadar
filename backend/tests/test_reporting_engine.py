"""Tests for executive CSV, XLSX, and PDF reporting exports and /api/v1/reports."""

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import User
from app.seeds.run_seed import run_full_synthetic_seed


def test_reports_preview_and_multi_format_exports(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "artifacts_dir", tmp_path)
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=190, days_back=120)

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

    # QC inspector lacks reports:export permission
    assert (
        client.get(
            "/api/v1/reports/export?report_type=financial_impact&format=pdf",
            headers=ins_headers,
        ).status_code
        == 403
    )

    for r_type in (
        "executive_summary",
        "financial_impact",
        "supplier_quality",
        "ml_risk_intelligence",
    ):
        prev = client.get(f"/api/v1/reports/preview?report_type={r_type}", headers=ad_headers)
        assert prev.status_code == 200
        assert len(prev.json()["sections"]) >= 2

    csv_resp = client.get(
        "/api/v1/reports/export?report_type=executive_summary&format=csv", headers=ad_headers
    )
    assert csv_resp.status_code == 200
    assert "ReturnRadar Executive" in csv_resp.text

    xlsx_resp = client.get(
        "/api/v1/reports/export?report_type=financial_impact&format=xlsx", headers=ad_headers
    )
    assert xlsx_resp.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_resp.content))
    assert "KPI Summary" in wb.sheetnames
    assert len(wb.sheetnames) >= 3

    pdf_resp = client.get(
        "/api/v1/reports/export?report_type=supplier_quality&format=pdf", headers=ad_headers
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:5] == b"%PDF-"
