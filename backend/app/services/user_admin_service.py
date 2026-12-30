"""User administration, role inspection, and audit log query service."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password
from app.models.auth import AuditLog, Role, RolePermission, User
from app.schemas.auth import (
    AuditLogResponse,
    RoleSummary,
    UserCreateRequest,
    UserProfileResponse,
    UserUpdateRequest,
)
from app.services.auth_service import record_audit_event, serialize_user_profile


def list_users(
    db: Session, *, limit: int = 50, offset: int = 0
) -> tuple[list[UserProfileResponse], int]:
    """Return paginated users with resolved role and permissions."""
    total = db.scalar(select(func.count(User.id))) or 0
    stmt = (
        select(User)
        .options(
            selectinload(User.role)
            .selectinload(Role.role_permissions)
            .selectinload(RolePermission.permission)
        )
        .order_by(User.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    users = db.scalars(stmt).all()
    return [serialize_user_profile(u) for u in users], int(total)


def create_user(
    db: Session, *, payload: UserCreateRequest, actor: User
) -> UserProfileResponse:
    """Create a new platform user with an assigned role and audit trail."""
    normalized_email = payload.email.lower().strip()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with email '{normalized_email}' already exists",
        )

    role = db.scalar(
        select(Role)
        .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
        .where(Role.name == payload.role_name)
    )
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role '{payload.role_name}' does not exist",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        department=payload.department,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="admin.user_created",
        entity_type="user",
        entity_id=str(user.id),
        details={"email": user.email, "role": role.name},
    )
    db.commit()
    db.refresh(user)
    return serialize_user_profile(user)


def update_user(
    db: Session, *, user_id: uuid.UUID, payload: UserUpdateRequest, actor: User
) -> UserProfileResponse:
    """Update a user's role, department, display name, or active state."""
    stmt = (
        select(User)
        .options(
            selectinload(User.role)
            .selectinload(Role.role_permissions)
            .selectinload(RolePermission.permission)
        )
        .where(User.id == user_id)
    )
    user = db.scalar(stmt)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user.id == actor.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active account",
        )

    changes: dict[str, object] = {}
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changes["full_name"] = user.full_name
    if payload.department is not None:
        user.department = payload.department
        changes["department"] = user.department
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes["is_active"] = user.is_active
    if payload.role_name is not None:
        role = db.scalar(select(Role).where(Role.name == payload.role_name))
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Role '{payload.role_name}' does not exist",
            )
        user.role_id = role.id
        changes["role_name"] = role.name

    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="admin.user_updated",
        entity_type="user",
        entity_id=str(user.id),
        details=changes,
    )
    db.commit()
    db.expire_all()
    refreshed = db.scalar(stmt)
    assert refreshed is not None
    return serialize_user_profile(refreshed)


def list_roles(db: Session) -> list[RoleSummary]:
    """Return all configured RBAC roles and their granted permission codes."""
    roles = db.scalars(
        select(Role)
        .options(selectinload(Role.role_permissions).selectinload(RolePermission.permission))
        .order_by(Role.name.asc())
    ).all()
    return [
        RoleSummary(
            id=r.id,
            name=r.name,
            description=r.description,
            is_system=r.is_system,
            permissions=sorted(
                {rp.permission.code for rp in r.role_permissions if rp.permission}
            ),
        )
        for r in roles
    ]


def list_audit_logs(
    db: Session,
    *,
    action: str | None = None,
    entity_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[AuditLogResponse], int]:
    """Query immutable audit logs with optional action/entity filtering."""
    filters = []
    if action:
        filters.append(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        filters.append(AuditLog.entity_type == entity_type)

    total_stmt = select(func.count(AuditLog.id)).where(*filters)
    total = db.scalar(total_stmt) or 0

    rows = db.scalars(
        select(AuditLog)
        .where(*filters)
        .order_by(desc(AuditLog.created_at))
        .offset(offset)
        .limit(limit)
    ).all()
    return [AuditLogResponse.model_validate(row) for row in rows], int(total)
