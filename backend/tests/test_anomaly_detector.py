"""Tests for Module 10 statistical + IsolationForest anomaly detection engine."""

from sqlalchemy.orm import Session

from app.ml.anomaly_detector import list_anomalies, run_anomaly_detection_scan
from app.seeds.run_seed import run_full_synthetic_seed


def test_anomaly_detection_scan_identifies_explainable_alerts(db_session: Session) -> None:
    run_full_synthetic_seed(db_session, num_customers=50, num_orders=240, days_back=150)

    scan1 = run_anomaly_detection_scan(db_session)
    assert scan1["scanned_returns"] > 0
    assert scan1["anomalies_detected_or_updated"] >= 1

    alerts = list_anomalies(db_session, status="open")
    assert len(alerts) >= 1
    for a in alerts:
        assert a["explanation"]
        assert a["severity"] in {"medium", "high", "critical"}

    # Re-running scan deduplicates open anomalies cleanly
    count_before = len(alerts)
    run_anomaly_detection_scan(db_session)
    count_after = len(list_anomalies(db_session, status="open"))
    assert count_after == count_before
