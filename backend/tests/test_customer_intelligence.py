"""Tests for Module 4 customer return intelligence, PII protection, and explainable risk."""

import uuid
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.seeds.run_seed import run_full_synthetic_seed
from app.services.customer_intelligence import (
    compute_customer_intelligence,
    get_customer_return_history,
)


def test_customer_intelligence_segmentation_and_pii_masking(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=40, num_orders=180, days_back=120)

    analyst_viewer = SimpleNamespace(
        role=SimpleNamespace(name="analyst", role_permissions=[]),
    )
    res_masked = compute_customer_intelligence(db_session, viewer=analyst_viewer)  # type: ignore[arg-type]
    assert res_masked["summary"]["active_customers"] > 0
    assert len(res_masked["segmentation"]) >= 2
    assert "***@" in res_masked["customers"][0]["email"]
    assert res_masked["customers"][0]["automated_action_taken"] == "none_advisory_only"

    admin_viewer = SimpleNamespace(
        role=SimpleNamespace(name="admin", role_permissions=[]),
    )
    res_unmasked = compute_customer_intelligence(db_session, viewer=admin_viewer)  # type: ignore[arg-type]
    assert "***@" not in res_unmasked["customers"][0]["email"]

    cid = uuid.UUID(res_unmasked["customers"][0]["customer_id"])
    history = get_customer_return_history(db_session, cid, viewer=admin_viewer)  # type: ignore[arg-type]
    assert history["profile"]["customer_id"] == str(cid)
