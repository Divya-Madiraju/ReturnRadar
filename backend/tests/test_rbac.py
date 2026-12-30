"""Unit tests for RBAC permission enforcement and customer PII masking."""

from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.rbac import (
    ROLE_PERMISSION_MAP,
    apply_customer_pii_policy,
    get_current_user,
    get_role_permissions,
    require_permissions,
    require_roles,
)


def _fake_user(role_name: str) -> SimpleNamespace:
    return SimpleNamespace(
        id="u-1",
        email=f"{role_name}@returnradar.io",
        is_active=True,
        role=SimpleNamespace(name=role_name, role_permissions=[]),
    )


def test_role_permission_separation() -> None:
    analyst_perms = get_role_permissions("analyst")
    assert "ml:run" in analyst_perms
    assert "financials:read" in analyst_perms
    assert "customers:pii_read" not in analyst_perms
    assert "admin:users" not in analyst_perms

    admin_perms = get_role_permissions("admin")
    assert "admin:users" in admin_perms
    assert "customers:pii_read" in admin_perms
    assert set(ROLE_PERMISSION_MAP["viewer"]) <= admin_perms


def test_pii_masking_policy() -> None:
    raw = {"email": "alice.johnson@example.com", "phone": "+1-415-555-8932", "segment": "vip"}
    masked = apply_customer_pii_policy(raw, get_role_permissions("analyst"))
    assert masked["email"] == "al***@example.com"
    assert masked["phone"] == "***-***-8932"
    assert masked["segment"] == "vip"

    unmasked = apply_customer_pii_policy(raw, get_role_permissions("return_manager"))
    assert unmasked["email"] == "alice.johnson@example.com"
    assert unmasked["phone"] == "+1-415-555-8932"


@pytest.mark.parametrize(
    ("role_name", "expected_status"),
    [("viewer", 403), ("analyst", 403), ("admin", 200)],
)
def test_rbac_dependencies_in_fastapi(role_name: str, expected_status: int) -> None:
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: _fake_user(role_name)

    @app.get("/admin-only")
    def admin_only(_: SimpleNamespace = Depends(require_permissions("admin:users"))) -> dict:
        return {"ok": True}

    @app.get("/roles-only")
    def roles_only(_: SimpleNamespace = Depends(require_roles("admin", "return_manager"))) -> dict:
        return {"ok": True}

    client = TestClient(app)
    assert client.get("/admin-only").status_code == expected_status
    assert client.get("/roles-only").status_code == expected_status
