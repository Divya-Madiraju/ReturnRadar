"""Module 10: Statistical and IsolationForest anomaly detection with explainable alerts."""

from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import User
from app.models.catalog import Product
from app.models.intelligence import AnomalyRecord
from app.models.operations import ProductDefect
from app.models.orders import OrderItem
from app.models.returns import Refund, ReturnItem, ReturnRequest


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _severity_from_score(score: float) -> str:
    if score >= 3.5:
        return "critical"
    if score >= 2.5:
        return "high"
    return "medium"


def _upsert_anomaly(
    db: Session,
    *,
    anomaly_type: str,
    entity_type: str,
    entity_id: str,
    severity: str,
    anomaly_score: float,
    expected_value: float,
    observed_value: float,
    explanation: str,
    details: dict[str, Any],
) -> AnomalyRecord:
    existing = db.scalar(
        select(AnomalyRecord).where(
            AnomalyRecord.anomaly_type == anomaly_type,
            AnomalyRecord.entity_type == entity_type,
            AnomalyRecord.entity_id == entity_id,
            AnomalyRecord.status == "open",
        )
    )
    now = datetime.now(UTC)
    if existing is not None:
        existing.severity = severity
        existing.anomaly_score = Decimal(f"{anomaly_score:.4f}")
        existing.expected_value = Decimal(f"{expected_value:.4f}")
        existing.observed_value = Decimal(f"{observed_value:.4f}")
        existing.explanation = explanation
        existing.details = details
        existing.detected_at = now
        return existing

    rec = AnomalyRecord(
        anomaly_type=anomaly_type,
        entity_type=entity_type,
        entity_id=entity_id,
        severity=severity,
        anomaly_score=Decimal(f"{anomaly_score:.4f}"),
        expected_value=Decimal(f"{expected_value:.4f}"),
        observed_value=Decimal(f"{observed_value:.4f}"),
        explanation=explanation,
        details=details,
        status="open",
        detected_at=now,
    )
    db.add(rec)
    return rec


def run_anomaly_detection_scan(db: Session) -> dict[str, Any]:
    """Run statistical + IsolationForest scans for spikes, refunds, batches, and agent activity."""
    settings = get_settings()
    z_thresh = settings.anomaly_zscore_threshold
    detected: list[AnomalyRecord] = []

    # 1. Daily return volume spikes (Robust Z-Score)
    ret_reqs = db.scalars(select(ReturnRequest)).all()
    daily_counts: Counter[str] = Counter()
    for r in ret_reqs:
        daily_counts[_utc(r.requested_at).strftime("%Y-%m-%d")] += 1

    if len(daily_counts) >= 7:
        days_sorted = sorted(daily_counts.keys())
        vals = np.array([daily_counts[d] for d in days_sorted], dtype=float)
        mean_v = float(np.mean(vals))
        std_v = float(np.std(vals)) or 1.0
        for d, v in zip(days_sorted[-14:], vals[-14:], strict=False):
            z = (v - mean_v) / std_v
            if z >= max(2.0, z_thresh - 0.3):
                detected.append(
                    _upsert_anomaly(
                        db,
                        anomaly_type="volume_spike",
                        entity_type="calendar_day",
                        entity_id=d,
                        severity=_severity_from_score(z),
                        anomaly_score=round(z, 3),
                        expected_value=round(mean_v, 2),
                        observed_value=round(v, 2),
                        explanation=(
                            f"Return volume on {d} reached {int(v)} requests vs historical "
                            f"daily mean of {mean_v:.1f} (Z={z:.2f})."
                        ),
                        details={"date": d, "z_score": round(z, 2)},
                    )
                )

    # 2. Product & batch quality anomalies via IsolationForest
    products = db.scalars(select(Product)).all()
    sold_by_prod: Counter[Any] = Counter()
    for oi in db.scalars(select(OrderItem)).all():
        sold_by_prod[oi.product_id] += int(oi.quantity)

    ret_by_prod: Counter[Any] = Counter()
    recent_ret_by_prod: Counter[Any] = Counter()
    cutoff_21 = datetime.now(UTC) - timedelta(days=21)
    ret_req_dates = {r.id: _utc(r.requested_at) for r in ret_reqs}
    batch_returns: Counter[str] = Counter()
    for ri in db.scalars(select(ReturnItem)).all():
        ret_by_prod[ri.product_id] += int(ri.quantity)
        if ri.batch_code:
            batch_returns[ri.batch_code] += int(ri.quantity)
        if ret_req_dates.get(ri.return_request_id, cutoff_21) >= cutoff_21:
            recent_ret_by_prod[ri.product_id] += int(ri.quantity)

    defects_by_prod: Counter[Any] = Counter()
    batch_defects: Counter[str] = Counter()
    for d in db.scalars(select(ProductDefect)).all():
        defects_by_prod[d.product_id] += 1
        if d.batch_code:
            batch_defects[d.batch_code] += 1

    feat_rows = []
    prod_list = []
    for p in products:
        sold = max(1, sold_by_prod[p.id])
        ret_rate = ret_by_prod[p.id] / sold
        defect_rate = defects_by_prod[p.id] / sold
        recent_share = recent_ret_by_prod[p.id] / max(1, ret_by_prod[p.id])
        feat_rows.append([ret_rate, defect_rate, recent_share, float(p.unit_price)])
        prod_list.append((p, sold, ret_rate, defect_rate))

    if len(feat_rows) >= 6:
        mat = np.asarray(feat_rows, dtype=float)
        iso = IsolationForest(contamination=0.14, random_state=42)
        preds = iso.fit_predict(mat)
        scores = -iso.decision_function(mat)
        avg_rate = float(np.mean(mat[:, 0]))
        for (p, sold, ret_rate, defect_rate), pred, iso_score in zip(
            prod_list, preds, scores, strict=False
        ):
            if pred == -1 and (ret_rate > avg_rate * 1.3 or defects_by_prod[p.id] >= 3):
                norm_score = min(5.0, max(2.2, 2.5 + float(iso_score) * 8.0))
                detected.append(
                    _upsert_anomaly(
                        db,
                        anomaly_type="product_return_anomaly",
                        entity_type="product",
                        entity_id=str(p.id),
                        severity=_severity_from_score(norm_score),
                        anomaly_score=round(norm_score, 3),
                        expected_value=round(avg_rate * 100.0, 2),
                        observed_value=round(ret_rate * 100.0, 2),
                        explanation=(
                            f"IsolationForest flagged SKU {p.sku} ({p.name}): {ret_rate*100:.1f}% "
                            f"return rate vs {avg_rate*100:.1f}% catalog avg and "
                            f"{defects_by_prod[p.id]} defects across {sold} sold units."
                        ),
                        details={
                            "sku": p.sku,
                            "batch_code": p.batch_code,
                            "defect_rate": round(defect_rate, 3),
                        },
                    )
                )

    # Batch defect concentration anomalies
    if batch_defects:
        b_vals = np.array(list(batch_defects.values()), dtype=float)
        b_mean = float(np.mean(b_vals))
        for b_code, d_cnt in batch_defects.items():
            if d_cnt >= max(4, b_mean * 1.8):
                ratio_score = min(4.8, 2.3 + (d_cnt - b_mean) * 0.35)
                detected.append(
                    _upsert_anomaly(
                        db,
                        anomaly_type="batch_quality_anomaly",
                        entity_type="product_batch",
                        entity_id=b_code,
                        severity=_severity_from_score(ratio_score),
                        anomaly_score=round(ratio_score, 3),
                        expected_value=round(b_mean, 2),
                        observed_value=float(d_cnt),
                        explanation=(
                            f"Batch {b_code} accumulated {d_cnt} QC defects and "
                            f"{batch_returns[b_code]} returned units (mean: {b_mean:.1f})."
                        ),
                        details={"batch_code": b_code, "returned_units": batch_returns[b_code]},
                    )
                )

    # 3. Unusual refund activity (IQR upper fence)
    refunds = db.scalars(select(Refund)).all()
    if len(refunds) >= 8:
        amounts = np.array([float(r.amount) for r in refunds], dtype=float)
        q1, q3 = np.percentile(amounts, [25, 75])
        iqr = max(10.0, float(q3 - q1))
        upper_fence = float(q3 + 1.5 * iqr)
        for rfd in refunds:
            amt = float(rfd.amount)
            if amt > upper_fence:
                z = 2.6 + (amt - upper_fence) / iqr
                detected.append(
                    _upsert_anomaly(
                        db,
                        anomaly_type="unusual_refund_activity",
                        entity_type="refund",
                        entity_id=rfd.reference_number,
                        severity=_severity_from_score(z),
                        anomaly_score=round(min(5.0, z), 3),
                        expected_value=round(float(q3), 2),
                        observed_value=round(amt, 2),
                        explanation=(
                            f"Refund {rfd.reference_number} for ${amt:.2f} exceeded IQR upper "
                            f"threshold of ${upper_fence:.2f}."
                        ),
                        details={"reference_number": rfd.reference_number},
                    )
                )

    # 4. Unusual employee override / approval activity
    agent_total: Counter[Any] = Counter()
    agent_overrides: Counter[Any] = Counter()
    for req in ret_reqs:
        if req.assigned_agent_id:
            agent_total[req.assigned_agent_id] += 1
            if not req.policy_eligible or req.policy_override_reason:
                agent_overrides[req.assigned_agent_id] += 1

    users_by_id = {u.id: u for u in db.scalars(select(User)).all()}
    for uid, total in agent_total.items():
        if total >= 5:
            ov = agent_overrides[uid]
            ov_rate = ov / total
            if ov_rate >= 0.35:
                usr = users_by_id.get(uid)
                label = usr.email if usr else str(uid)
                detected.append(
                    _upsert_anomaly(
                        db,
                        anomaly_type="unusual_employee_activity",
                        entity_type="user",
                        entity_id=str(uid),
                        severity="high",
                        anomaly_score=round(2.6 + ov_rate * 2.0, 3),
                        expected_value=10.0,
                        observed_value=round(ov_rate * 100.0, 1),
                        explanation=(
                            f"Agent {label} processed policy overrides on {ov} of {total} "
                            f"returns ({ov_rate*100:.1f}%)."
                        ),
                        details={"agent_email": label, "overrides": ov, "total": total},
                    )
                )

    db.commit()
    return {
        "scanned_returns": len(ret_reqs),
        "anomalies_detected_or_updated": len(detected),
    }


def list_anomalies(db: Session, *, status: str | None = None) -> list[dict[str, Any]]:
    stmt = select(AnomalyRecord).order_by(
        desc(AnomalyRecord.anomaly_score), desc(AnomalyRecord.detected_at)
    )
    if status:
        stmt = stmt.where(AnomalyRecord.status == status)
    rows = db.scalars(stmt).all()
    by_sev: dict[str, int] = defaultdict(int)
    for r in rows:
        by_sev[r.severity] += 1
    return [
        {
            "id": str(r.id),
            "anomaly_type": r.anomaly_type,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "severity": r.severity,
            "anomaly_score": float(r.anomaly_score),
            "expected_value": float(r.expected_value) if r.expected_value is not None else None,
            "observed_value": float(r.observed_value) if r.observed_value is not None else None,
            "explanation": r.explanation,
            "details": r.details,
            "status": r.status,
            "detected_at": r.detected_at.isoformat(),
        }
        for r in rows
    ]
