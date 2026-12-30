"""Integration test verifying Alembic schema migration on real PostgreSQL 16."""

from sqlalchemy import create_engine, inspect

from app.core.config import get_settings


def _pg_reachable(url: str) -> bool:
    try:
        eng = create_engine(url, connect_args={"connect_timeout": 2})
        with eng.connect():
            return True
    except Exception:
        return False


def test_postgres_has_all_migrated_tables() -> None:
    url = get_settings().test_database_url
    if not _pg_reachable(url):
        import pytest

        pytest.skip("PostgreSQL test instance not reachable from current network sandbox")

    eng = create_engine(url)
    tables = set(inspect(eng).get_table_names())
    assert "alembic_version" in tables
    for expected in (
        "users",
        "roles",
        "products",
        "suppliers",
        "orders",
        "return_requests",
        "refunds",
        "product_inspections",
        "ml_predictions",
        "recommendations",
    ):
        assert expected in tables
