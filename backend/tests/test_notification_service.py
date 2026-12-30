"""Tests for Section 12 alert evaluation, workflow execution logs, and notifications."""

import uuid

from sqlalchemy.orm import Session

from app.ml.anomaly_detector import run_anomaly_detection_scan
from app.ml.fraud_risk_engine import run_fraud_risk_scan
from app.seeds.run_seed import run_full_synthetic_seed
from app.services.notification_service import (
    evaluate_alert_rules,
    list_notifications,
    list_workflow_executions,
    mark_notification_read,
    run_automation_workflow,
)


def test_alert_rules_and_automation_workflows(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=45, num_orders=230, days_back=150)
    run_anomaly_detection_scan(db_session)
    run_fraud_risk_scan(db_session)

    ev1 = evaluate_alert_rules(db_session)
    assert ev1["new_notifications"] >= 4
    assert ev1["total_conditions_matched"] >= 4

    # Re-evaluating unread alerts avoids duplicate notification flood
    ev2 = evaluate_alert_rules(db_session)
    assert ev2["new_notifications"] == 0

    notifs = list_notifications(db_session, unread_only=True)
    assert notifs["unread_count"] >= 4
    alert_types = {n["alert_type"] for n in notifs["items"]}
    assert "high_product_return_rate" in alert_types
    assert "supplier_quality_problem" in alert_types

    first_id = notifs["items"][0]["id"]
    marked = mark_notification_read(db_session, notification_id=uuid.UUID(first_id))
    assert marked["is_read"] is True

    wf_sum = run_automation_workflow(db_session, workflow_name="automated_return_summary")
    assert wf_sum["status"] == "completed"
    wf_risk = run_automation_workflow(db_session, workflow_name="risk_investigation_assignment")
    assert wf_risk["status"] == "completed"
    wf_sup = run_automation_workflow(db_session, workflow_name="supplier_quality_digest")
    assert wf_sup["status"] == "completed"

    logs = list_workflow_executions(db_session)
    assert len(logs) >= 5
    wf_names = {w["workflow_name"] for w in logs}
    assert {
        "alert_rules_evaluation",
        "automated_return_summary",
        "risk_investigation_assignment",
        "supplier_quality_digest",
    }.issubset(wf_names)
