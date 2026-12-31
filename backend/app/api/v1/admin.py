"""Administration endpoints for users, RBAC roles, and audit logs."""

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.auth import (
    AuditLogResponse,
    RoleSummary,
    UserCreateRequest,
    UserProfileResponse,
    UserUpdateRequest,
)
from app.services.backup_service import (
    create_json_snapshot,
    list_snapshots,
    resolve_backup_path,
    verify_snapshot_payload,
    verify_stored_snapshot,
)
from app.services.user_admin_service import (
    create_user,
    list_audit_logs,
    list_roles,
    list_users,
    update_user,
)

router = APIRouter(prefix="/admin", tags=["administration"])


@router.get("/users")
def get_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_permissions("admin:users")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List platform user accounts with pagination."""
    items, total = list_users(db, limit=limit, offset=offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/users", response_model=UserProfileResponse, status_code=201)
def post_user(
    payload: UserCreateRequest,
    actor: User = Depends(require_permissions("admin:users")),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Create a new platform user."""
    return create_user(db, payload=payload, actor=actor)


@router.patch("/users/{user_id}", response_model=UserProfileResponse)
def patch_user(
    user_id: uuid.UUID,
    payload: UserUpdateRequest,
    actor: User = Depends(require_permissions("admin:users")),
    db: Session = Depends(get_db),
) -> UserProfileResponse:
    """Update a user's role, department, or active status."""
    return update_user(db, user_id=user_id, payload=payload, actor=actor)


@router.get("/roles", response_model=list[RoleSummary])
def get_roles(
    _: User = Depends(require_permissions("admin:users")),
    db: Session = Depends(get_db),
) -> list[RoleSummary]:
    """List configured RBAC roles and permissions."""
    return list_roles(db)


@router.get("/audit-logs")
def get_audit_logs(
    action: str | None = None,
    entity_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_permissions("admin:users")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Retrieve immutable security and administrative audit logs."""
    items: list[AuditLogResponse]
    items, total = list_audit_logs(
        db, action=action, entity_type=entity_type, limit=limit, offset=offset
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


class BackupVerifyRequest(BaseModel):
    filename: str | None = None
    snapshot: dict[str, object] | None = None


@router.get("/backup")
def get_backups(
    _: User = Depends(require_permissions("admin:backup")),
) -> dict[str, object]:
    """List persisted JSON database backup snapshots."""
    items = list_snapshots()
    return {"total": len(items), "items": items}


@router.post("/backup", status_code=201)
def create_backup(
    actor: User = Depends(require_permissions("admin:backup")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Create a SHA-256 verified JSON database snapshot."""
    return create_json_snapshot(db, actor=actor)


@router.get("/backup/{filename}/download")
def download_backup(
    filename: str,
    _: User = Depends(require_permissions("admin:backup")),
) -> FileResponse:
    """Download a persisted JSON snapshot archive."""
    path = resolve_backup_path(filename)
    return FileResponse(
        path=str(path),
        filename=path.name,
        media_type="application/json",
    )


@router.post("/backup/verify")
def verify_backup(
    payload: BackupVerifyRequest,
    actor: User = Depends(require_permissions("admin:backup")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Verify integrity checksum of a persisted snapshot file or uploaded payload."""
    if payload.filename:
        return verify_stored_snapshot(db, filename=payload.filename, actor=actor)
    if payload.snapshot is not None:
        return verify_snapshot_payload(dict(payload.snapshot))
    return {"valid": False, "detail": "Provide either 'filename' or 'snapshot'"}
