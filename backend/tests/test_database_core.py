"""Tests for database Base metadata, mixins, transaction helper, and Alembic config."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import MetaData, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.database import NAMING_CONVENTION, Base, TimestampMixin, UUIDMixin, db_transaction


class _IsolatedBase(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class _SampleRecord(UUIDMixin, TimestampMixin, _IsolatedBase):
    __tablename__ = "sample_records"
    label: Mapped[str] = mapped_column(String(64), nullable=False)


def test_base_metadata_naming_conventions() -> None:
    assert "pk" in Base.metadata.naming_convention
    assert "fk" in Base.metadata.naming_convention
    assert "ix" in Base.metadata.naming_convention
    cols = set(_SampleRecord.__table__.columns.keys())
    assert {"id", "created_at", "updated_at", "label"} <= cols


def test_alembic_script_directory_loads() -> None:
    alembic_ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(alembic_ini))
    scripts = ScriptDirectory.from_config(cfg)
    assert scripts.dir.endswith("alembic")


def test_db_transaction_commits_and_rolls_back() -> None:
    class FakeSession:
        def __init__(self) -> None:
            self.committed = False
            self.rolled_back = False

        def commit(self) -> None:
            self.committed = True

        def rollback(self) -> None:
            self.rolled_back = True

    s1 = FakeSession()
    with db_transaction(s1):  # type: ignore[arg-type]
        pass
    assert s1.committed and not s1.rolled_back

    s2 = FakeSession()
    try:
        with db_transaction(s2):  # type: ignore[arg-type]
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert s2.rolled_back and not s2.committed


def test_composite_performance_indexes_registered_in_metadata() -> None:
    expected = {
        "return_requests": "ix_return_requests_order_status",
        "return_items": "ix_return_items_request_product",
        "refunds": "ix_refunds_request_status",
        "notifications": "ix_notifications_alert_type_read",
        "audit_logs": "ix_audit_logs_action_created",
    }
    for table_name, index_name in expected.items():
        table = Base.metadata.tables[table_name]
        assert index_name in {idx.name for idx in table.indexes}
