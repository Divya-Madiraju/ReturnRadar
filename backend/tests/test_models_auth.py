"""Tests for authentication, RBAC, and audit log ORM models."""

from app.core.database import Base
from app.models.auth import AuditLog, Permission, Role, RolePermission, User


def test_auth_tables_registered_in_metadata() -> None:
    expected = {"roles", "permissions", "role_permissions", "users", "audit_logs"}
    assert expected <= set(Base.metadata.tables.keys())


def test_auth_foreign_keys_and_constraints() -> None:
    user_fks = {fk.column.table.name for fk in User.__table__.foreign_keys}
    assert user_fks == {"roles"}

    rp_constraints = {c.name for c in RolePermission.__table__.constraints}
    assert "uq_role_permission_pair" in rp_constraints

    audit_indexes = {ix.name for ix in AuditLog.__table__.indexes}
    assert "ix_audit_logs_entity_created" in audit_indexes

    assert Permission.__table__.c.code.unique is True
    assert Role.__table__.c.name.unique is True
