"""Shared test fixtures supporting both isolated SQLite unit tests and live PostgreSQL."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.rbac import ensure_default_roles_and_permissions
from app.core.security import hash_password
from app.main import create_app
from app.models.auth import Role, User


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide a clean isolated database session for API and service tests."""
    use_pg = os.getenv("RETURNRADAR_USE_POSTGRES") == "1"
    if use_pg:
        url = get_settings().test_database_url
        engine = create_engine(url, pool_pre_ping=True)
        with engine.begin() as conn:
            existing = [
                f'"{name}"'
                for name in inspect(conn).get_table_names()
                if name != "alembic_version"
            ]
            if existing:
                conn.execute(
                    text(f"TRUNCATE TABLE {', '.join(existing)} RESTART IDENTITY CASCADE")
                )
    else:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    try:
        ensure_default_roles_and_permissions(session)
        yield session
    finally:
        session.close()
        if not use_pg:
            Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test DB session."""
    app = create_app(Settings(environment="test"))
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    """Create and return an active admin user for authenticated API tests."""
    role = db_session.query(Role).filter(Role.name == "admin").one()
    user = User(
        email="admin@returnradar.io",
        full_name="Platform Admin",
        password_hash=hash_password("AdminPass#2026"),
        role_id=role.id,
        department="Engineering",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user
