"""Authentication, user profile, role, and audit log schemas."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """Email and password login credentials."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    """Refresh token payload for issuing a fresh access token."""

    refresh_token: str = Field(min_length=10)


class ChangePasswordRequest(BaseModel):
    """Authenticated user password rotation request."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserProfileResponse(BaseModel):
    """Authenticated user summary with resolved role and permission set."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    department: str | None = None
    is_active: bool
    permissions: list[str]
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    """Access and refresh JWT pair with user profile."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserProfileResponse


class RoleSummary(BaseModel):
    """Role descriptor with assigned permissions."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None = None
    is_system: bool
    permissions: list[str] = Field(default_factory=list)


class UserCreateRequest(BaseModel):
    """Admin request to create a platform user."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role_name: str = Field(min_length=2, max_length=64)
    department: str | None = Field(default=None, max_length=80)


class UserUpdateRequest(BaseModel):
    """Admin request to update user profile, role, or activation state."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role_name: str | None = Field(default=None, min_length=2, max_length=64)
    department: str | None = Field(default=None, max_length=80)
    is_active: bool | None = None


class AuditLogResponse(BaseModel):
    """Immutable audit log event view."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    action: str
    entity_type: str
    entity_id: str | None = None
    ip_address: str | None = None
    details: dict[str, Any] | None = None
    notes: str | None = None
    created_at: datetime
