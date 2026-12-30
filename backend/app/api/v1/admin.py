"""Administration endpoints for users, RBAC roles, and audit logs."""

import uuid

from fastapi import APIRouter, Depends, Query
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
