"""Authentication endpoints for login, refresh, profile, logout, and password change."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import get_current_user
from app.models.auth import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserProfileResponse,
)
from app.services.auth_service import (
    authenticate_user,
    record_audit_event,
    refresh_session_token,
    rotate_user_password,
    serialize_user_profile,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate with email and password and receive JWT tokens."""
    client_ip = request.client.host if request.client else None
    return authenticate_user(
        db, email=payload.email, password=payload.password, ip_address=client_ip
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Exchange a valid refresh token for a new access and refresh token pair."""
    return refresh_session_token(db, refresh_token=payload.refresh_token)


@router.get("/me", response_model=UserProfileResponse)
def read_me(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    """Return the authenticated user's profile and permission matrix."""
    return serialize_user_profile(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Rotate password for the authenticated user."""
    rotate_user_password(
        db,
        user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    return {"message": "Password updated successfully"}


@router.post("/logout")
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Record an explicit logout audit event."""
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="auth.logout",
        entity_type="user",
        entity_id=str(current_user.id),
    )
    db.commit()
    return {"message": "Logged out successfully"}
