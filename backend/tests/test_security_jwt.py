"""Tests for Argon2 password hashing and JWT access/refresh token lifecycle."""

from datetime import UTC, datetime, timedelta

import pytest
from jose import jwt

from app.core.config import get_settings
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("SecureReturnRadar#2026")
    assert hashed.startswith("$argon2")
    assert verify_password("SecureReturnRadar#2026", hashed) is True
    assert verify_password("WrongPassword123", hashed) is False

    with pytest.raises(ValueError):
        hash_password("short")


def test_jwt_access_and_refresh_tokens() -> None:
    access = create_access_token("user-1", "analyst@returnradar.io", "analyst")
    refresh = create_refresh_token("user-1", "analyst@returnradar.io", "analyst")

    decoded_access = decode_token(access, expected_type="access")
    assert decoded_access.sub == "user-1"
    assert decoded_access.role == "analyst"

    decoded_refresh = decode_token(refresh, expected_type="refresh")
    assert decoded_refresh.token_type == "refresh"

    with pytest.raises(InvalidTokenError):
        decode_token(access, expected_type="refresh")


def test_expired_and_tampered_jwt_rejected() -> None:
    settings = get_settings()
    expired_payload = {
        "sub": "user-2",
        "email": "u2@returnradar.io",
        "role": "viewer",
        "token_type": "access",
        "jti": "expired-jti",
        "exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()),
    }
    expired_token = jwt.encode(
        expired_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )
    with pytest.raises(InvalidTokenError):
        decode_token(expired_token, expected_type="access")

    with pytest.raises(InvalidTokenError):
        decode_token(expired_token + "tamper", expected_type="access")
