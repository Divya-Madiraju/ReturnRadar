"""Tests for pagination, whitelisted sorting, and domain exception envelopes."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import DomainNotFoundError
from app.core.pagination import PageParams, apply_sorting, paginate_query
from app.main import create_app
from app.models.auth import Role


def test_pagination_and_whitelisted_sorting(db_session: Session) -> None:
    params = PageParams(page=1, page_size=3, sort_by="name", sort_dir="asc")
    stmt = apply_sorting(
        select(Role),
        sort_by=params.sort_by,
        sort_dir=params.sort_dir,
        allowed_columns={"name": Role.name},
        default_order=Role.created_at.desc(),
    )
    page = paginate_query(db_session, stmt, params=params, serializer=lambda r: r.name)
    assert page.total >= 8
    assert len(page.items) == 3
    assert page.items == sorted(page.items)
    assert page.total_pages >= 3

    # Unknown sort_by safely falls back to default_order without error
    unsafe_stmt = apply_sorting(
        select(Role),
        sort_by="DROP TABLE roles;--",
        sort_dir="desc",
        allowed_columns={"name": Role.name},
        default_order=Role.name.desc(),
    )
    page2 = paginate_query(db_session, unsafe_stmt, params=params, serializer=lambda r: r.name)
    assert page2.items[0] == "viewer"


def test_domain_exception_handler_envelope() -> None:
    app = create_app(Settings(environment="test"))

    @app.get("/raise-not-found")
    def _raise() -> None:
        raise DomainNotFoundError("Return #RR-999 not found")

    client = TestClient(app)
    resp = client.get("/raise-not-found", headers={"X-Correlation-ID": "err-trace-1"})
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"] == "not_found"
    assert body["detail"] == "Return #RR-999 not found"
    assert body["correlation_id"] == "err-trace-1"
