"""Authentication, token lifecycle, password rotation, and audit logging service."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.rbac import get_role_permissions
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    needs_password_rehash,
    verify_password,
)
from app.models.auth import AuditLog, Role, RolePermission, User
from app.schemas.auth import TokenResponse, UserProfileResponse


def record_audit_event(
    db: Session,
    *,
    actor_user_id: Any = None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
    notes: str | None = None,
) -> AuditLog:
    """Persist an immutable audit log entry inside the active session."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        ip_address=ip_address,
        details=details,
        notes=notes,
    )
    db.add(entry)
    return entry


def serialize_user_profile(user: User) -> UserProfileResponse:
    """Serialize ORM user + resolved role permissions into API response schema."""
    role_name = user.role.name if user.role else "viewer"
    perms = sorted(get_role_permissions(role_name, user))
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=role_name,
        department=user.department,
        is_active=user.is_active,
        permissions=perms,
        last_login_at=user.last_login_at,
    )


def _load_user_by_email(db: Session, email: str) -> User | None:
    stmt = (
        select(User)
        .options(
            selectinload(User.role)
            .selectinload(Role.role_permissions)
            .selectinload(RolePermission.permission)
        )
        .where(User.email == email.lower().strip())
    )
    return db.scalar(stmt)


def _build_token_pair(user: User) -> TokenResponse:
    settings = get_settings()
    role_name = user.role.name if user.role else "viewer"
    access_token = create_access_token(str(user.id), user.email, role_name)
    refresh_token = create_refresh_token(str(user.id), user.email, role_name)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=serialize_user_profile(user),
    )


def authenticate_user(
    db: Session, *, email: str, password: str, ip_address: str | None = None
) -> TokenResponse:
    """Verify credentials, update last_login_at, log audit event, and issue JWTs."""
    user = _load_user_by_email(db, email)
    if user is None or not verify_password(password, user.password_hash):
        record_audit_event(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=email.lower().strip(),
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = datetime.now(UTC)

    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.login_success",
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return _build_token_pair(user)


def refresh_session_token(db: Session, *, refresh_token: str) -> TokenResponse:
    """Validate refresh JWT and issue a rotated access + refresh token pair."""
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
        user_id = uuid.UUID(payload.sub)
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        ) from exc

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
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or unavailable",
        )
    return _build_token_pair(user)


def rotate_user_password(
    db: Session, *, user: User, current_password: str, new_password: str
) -> None:
    """Verify current password and store a fresh Argon2id hash."""
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    user.password_hash = hash_password(new_password)
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.password_changed",
        entity_type="user",
        entity_id=str(user.id),
    )
    db.commit()
