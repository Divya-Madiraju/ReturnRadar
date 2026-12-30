"""Password hashing (Argon2) and JWT token creation/verification utilities."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jose import JWTError, jwt
from pydantic import BaseModel

from app.core.config import get_settings

_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


class InvalidTokenError(Exception):
    """Raised when a JWT fails signature, expiry, or type validation."""


class TokenPayload(BaseModel):
    """Validated claims extracted from a ReturnRadar JWT."""

    sub: str
    email: str
    role: str
    token_type: str
    jti: str
    exp: int


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if len(plain_password) < 8:
        raise ValueError("Password must be at least 8 characters long")
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored Argon2 hash."""
    try:
        return bool(_hasher.verify(password_hash, plain_password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_password_rehash(password_hash: str) -> bool:
    """Check whether stored password hash parameters should be upgraded."""
    try:
        return bool(_hasher.check_needs_rehash(password_hash))
    except InvalidHashError:
        return True


def _create_token(
    subject: str,
    email: str,
    role: str,
    token_type: str,
    expires_delta: timedelta,
) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "email": email,
        "role": role,
        "token_type": token_type,
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return str(
        jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    )


def create_access_token(subject: str, email: str, role: str) -> str:
    """Create a short-lived JWT access token."""
    settings = get_settings()
    return _create_token(
        subject=subject,
        email=email,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(subject: str, email: str, role: str) -> str:
    """Create a longer-lived JWT refresh token."""
    settings = get_settings()
    return _create_token(
        subject=subject,
        email=email,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str, expected_type: str | None = None) -> TokenPayload:
    """Decode and validate a JWT signature, expiry, and optional token_type."""
    settings = get_settings()
    try:
        raw = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        parsed = TokenPayload(**raw)
    except (JWTError, ValueError) as exc:
        raise InvalidTokenError("Invalid or expired authentication token") from exc

    if expected_type and parsed.token_type != expected_type:
        raise InvalidTokenError(f"Expected {expected_type} token, received {parsed.token_type}")
    return parsed
