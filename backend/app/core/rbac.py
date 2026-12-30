"""Role-based access control, permission matrix, FastAPI dependencies, and PII masking."""

import uuid
from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import InvalidTokenError, decode_token
from app.models.auth import Permission, Role, RolePermission, User

bearer_scheme = HTTPBearer(auto_error=False)

PERMISSION_CATALOG: list[tuple[str, str, str, str]] = [
    ("returns:read", "returns", "read", "View return requests and item timelines"),
    ("returns:write", "returns", "write", "Register and update return requests"),
    ("returns:approve", "returns", "approve", "Approve, reject, and authorize refunds"),
    ("analytics:read", "analytics", "read", "View operational and BI dashboards"),
    ("financials:read", "financials", "read", "View refund, recovery, and net impact data"),
    ("customers:pii_read", "customers", "pii_read", "View unmasked customer email and phone"),
    ("inspections:write", "inspections", "write", "Perform QC inspections and defect logging"),
    ("logistics:write", "logistics", "write", "Manage return pickups and warehouse receiving"),
    ("ml:run", "ml", "run", "Train models, run predictions, forecasts, and anomaly scans"),
    ("risk:investigate", "risk", "investigate", "Review risk assessments and investigation notes"),
    ("policies:admin", "policies", "admin", "Configure return policies and view violations"),
    ("reports:export", "reports", "export", "Generate and export CSV, Excel, and PDF reports"),
    ("admin:users", "admin", "users", "Manage platform users, roles, and audit logs"),
    ("admin:backup", "admin", "backup", "Run system snapshots, thresholds, and settings"),
]

ROLE_PERMISSION_MAP: dict[str, list[str]] = {
    "admin": [code for code, _, _, _ in PERMISSION_CATALOG],
    "return_manager": [
        "returns:read",
        "returns:write",
        "returns:approve",
        "analytics:read",
        "financials:read",
        "customers:pii_read",
        "inspections:write",
        "logistics:write",
        "risk:investigate",
        "policies:admin",
        "reports:export",
    ],
    "analyst": [
        "returns:read",
        "analytics:read",
        "financials:read",
        "ml:run",
        "risk:investigate",
        "reports:export",
    ],
    "finance_analyst": [
        "returns:read",
        "analytics:read",
        "financials:read",
        "reports:export",
    ],
    "qc_inspector": [
        "returns:read",
        "returns:write",
        "inspections:write",
        "analytics:read",
    ],
    "logistics_coordinator": [
        "returns:read",
        "returns:write",
        "logistics:write",
        "analytics:read",
    ],
    "risk_investigator": [
        "returns:read",
        "analytics:read",
        "customers:pii_read",
        "risk:investigate",
        "ml:run",
    ],
    "viewer": [
        "returns:read",
        "analytics:read",
    ],
}


def get_role_permissions(role_name: str, user: User | None = None) -> set[str]:
    """Resolve effective permission codes from DB role assignments or default role matrix."""
    if user is not None and user.role is not None and user.role.role_permissions:
        return {rp.permission.code for rp in user.role.role_permissions if rp.permission}
    return set(ROLE_PERMISSION_MAP.get(role_name, []))


def mask_email(email: str) -> str:
    """Mask local-part characters of an email address for non-PII roles."""
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    visible = local[:2] if len(local) > 2 else local[:1]
    return f"{visible}***@{domain}"


def mask_phone(phone: str | None) -> str | None:
    """Mask all but the last 4 digits of a customer phone number."""
    if not phone:
        return None
    digits = [c for c in phone if c.isdigit()]
    suffix = "".join(digits[-4:]) if len(digits) >= 4 else "****"
    return f"***-***-{suffix}"


def apply_customer_pii_policy(record: dict[str, Any], user_permissions: set[str]) -> dict[str, Any]:
    """Protect sensitive customer fields unless caller has customers:pii_read."""
    if "customers:pii_read" in user_permissions:
        return record
    sanitized = dict(record)
    if "email" in sanitized and isinstance(sanitized["email"], str):
        sanitized["email"] = mask_email(sanitized["email"])
    if "phone" in sanitized:
        sanitized["phone"] = mask_phone(sanitized["phone"])
    return sanitized


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate Bearer JWT and load active user with role and permissions."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
        )
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = uuid.UUID(payload.sub)
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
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
            detail="Account is inactive or not found",
        )
    return user


def require_permissions(*required: str) -> Callable[[User], User]:
    """Dependency enforcing that the authenticated user possesses all required permissions."""

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else ""
        effective = get_role_permissions(role_name, current_user)
        missing = [perm for perm in required if perm not in effective]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission(s): {', '.join(missing)}",
            )
        return current_user

    return _dependency


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Dependency enforcing that the user holds one of the allowed role names."""

    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{role_name}' is not authorized for this resource",
            )
        return current_user

    return _dependency


def ensure_default_roles_and_permissions(db: Session) -> dict[str, Role]:
    """Idempotently seed standard RBAC roles and permissions in PostgreSQL."""
    perm_by_code: dict[str, Permission] = {
        p.code: p for p in db.scalars(select(Permission)).all()
    }
    for code, resource, action, desc in PERMISSION_CATALOG:
        if code not in perm_by_code:
            perm = Permission(code=code, resource=resource, action=action, description=desc)
            db.add(perm)
            perm_by_code[code] = perm
    db.flush()

    roles_by_name: dict[str, Role] = {r.name: r for r in db.scalars(select(Role)).all()}
    for role_name, perm_codes in ROLE_PERMISSION_MAP.items():
        role = roles_by_name.get(role_name)
        if role is None:
            role = Role(
                name=role_name,
                description=f"Standard {role_name.replace('_', ' ')} role",
                is_system=True,
            )
            db.add(role)
            db.flush()
            roles_by_name[role_name] = role

        existing_ids = {
            rp.permission_id
            for rp in db.scalars(
                select(RolePermission).where(RolePermission.role_id == role.id)
            ).all()
        }
        for code in perm_codes:
            perm = perm_by_code[code]
            if perm.id not in existing_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    db.commit()
    return roles_by_name
