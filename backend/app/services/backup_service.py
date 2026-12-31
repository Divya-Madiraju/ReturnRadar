"""Database snapshot backup export, SHA-256 verification, and recovery metadata service."""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import DomainNotFoundError, DomainValidationError
from app.models.auth import User
from app.models.catalog import Brand, Product, ProductCategory, Supplier
from app.models.intelligence import Notification, Recommendation
from app.models.operations import ReturnPolicy
from app.models.orders import Customer, Order, OrderItem
from app.models.returns import Refund, ReturnItem, ReturnReason, ReturnRequest
from app.services.auth_service import record_audit_event

BACKUP_TABLES: tuple[tuple[str, Any], ...] = (
    ("product_categories", ProductCategory),
    ("brands", Brand),
    ("suppliers", Supplier),
    ("products", Product),
    ("customers", Customer),
    ("return_reasons", ReturnReason),
    ("return_policies", ReturnPolicy),
    ("orders", Order),
    ("order_items", OrderItem),
    ("return_requests", ReturnRequest),
    ("return_items", ReturnItem),
    ("refunds", Refund),
    ("recommendations", Recommendation),
    ("notifications", Notification),
)

_FILENAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]+\.json$")


def _backups_dir() -> Path:
    directory = get_settings().artifacts_dir / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _serialize_row(row: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in row.__table__.columns:
        if col.name == "password_hash":
            continue
        val = getattr(row, col.name)
        if isinstance(val, datetime):
            out[col.name] = val.isoformat()
        elif val is not None and not isinstance(val, (int, float, bool, str, list, dict)):
            out[col.name] = str(val)
        else:
            out[col.name] = val
    return out


def compute_tables_checksum(tables: dict[str, list[dict[str, Any]]]) -> str:
    """Compute canonical SHA-256 checksum over exported snapshot tables."""
    canonical = json.dumps(tables, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def create_json_snapshot(
    db: Session,
    *,
    actor: User,
) -> dict[str, Any]:
    """Export core operational tables to an audited, SHA-256 verified JSON snapshot."""
    now = datetime.now(UTC)
    tables: dict[str, list[dict[str, Any]]] = {}
    table_counts: dict[str, int] = {}

    for table_name, model_cls in BACKUP_TABLES:
        rows = db.scalars(select(model_cls)).all()
        serialized = [_serialize_row(r) for r in rows]
        tables[table_name] = serialized
        table_counts[table_name] = len(serialized)

    checksum = compute_tables_checksum(tables)
    total_records = sum(table_counts.values())
    filename = f"returnradar_backup_{now.strftime('%Y%m%dT%H%M%SZ')}_{checksum[:8]}.json"

    snapshot_payload = {
        "metadata": {
            "format_version": "1.0",
            "service": "ReturnRadar",
            "created_at": now.isoformat(),
            "created_by": actor.email,
            "total_records": total_records,
            "table_counts": table_counts,
            "sha256_checksum": checksum,
        },
        "tables": tables,
    }

    target_path = _backups_dir() / filename
    target_path.write_text(
        json.dumps(snapshot_payload, indent=2, default=str),
        encoding="utf-8",
    )

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="admin.backup_created",
        entity_type="backup",
        entity_id=filename,
        details={"total_records": total_records, "sha256_checksum": checksum},
    )
    db.commit()

    return {
        "filename": filename,
        "created_at": now.isoformat(),
        "created_by": actor.email,
        "size_bytes": target_path.stat().st_size,
        "total_records": total_records,
        "table_counts": table_counts,
        "sha256_checksum": checksum,
    }


def resolve_backup_path(filename: str) -> Path:
    """Validate snapshot filename and guard against directory traversal."""
    if not _FILENAME_PATTERN.match(filename):
        raise DomainValidationError("Invalid backup snapshot filename")
    root = _backups_dir().resolve()
    candidate = (root / filename).resolve()
    if candidate.parent != root:
        raise DomainValidationError("Invalid backup path")
    if not candidate.exists() or not candidate.is_file():
        raise DomainNotFoundError(f"Backup snapshot '{filename}' not found")
    return candidate


def list_snapshots() -> list[dict[str, Any]]:
    """List available JSON database snapshots sorted newest first."""
    root = _backups_dir()
    items: list[dict[str, Any]] = []
    for path in sorted(root.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            meta = data.get("metadata", {})
            items.append(
                {
                    "filename": path.name,
                    "created_at": meta.get("created_at")
                    or datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(),
                    "created_by": meta.get("created_by"),
                    "size_bytes": path.stat().st_size,
                    "total_records": int(meta.get("total_records", 0)),
                    "sha256_checksum": meta.get("sha256_checksum", ""),
                }
            )
        except (OSError, json.JSONDecodeError, ValueError):
            continue
    return items


def verify_snapshot_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate backup structure, table counts, and canonical SHA-256 digest."""
    metadata = payload.get("metadata")
    tables = payload.get("tables")
    if not isinstance(metadata, dict) or not isinstance(tables, dict):
        raise DomainValidationError("Snapshot payload must include 'metadata' and 'tables'")

    expected_checksum = str(metadata.get("sha256_checksum", ""))
    actual_checksum = compute_tables_checksum(tables)
    actual_counts = {
        k: len(v) if isinstance(v, list) else 0 for k, v in tables.items()
    }
    expected_counts = metadata.get("table_counts", {})
    counts_match = expected_counts == actual_counts
    valid = bool(expected_checksum) and expected_checksum == actual_checksum and counts_match

    return {
        "valid": valid,
        "expected_checksum": expected_checksum,
        "actual_checksum": actual_checksum,
        "counts_match": counts_match,
        "total_records": sum(actual_counts.values()),
        "table_counts": actual_counts,
    }


def verify_stored_snapshot(db: Session, *, filename: str, actor: User) -> dict[str, Any]:
    """Verify integrity checksum of a persisted JSON snapshot file."""
    path = resolve_backup_path(filename)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DomainValidationError("Corrupted JSON snapshot file") from exc

    result = verify_snapshot_payload(payload)
    result["filename"] = path.name
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="admin.backup_verified",
        entity_type="backup",
        entity_id=path.name,
        details={"valid": result["valid"], "total_records": result["total_records"]},
    )
    db.commit()
    return result
