"""Reusable pagination, whitelisted sorting, and paginated response helpers."""

import math
from collections.abc import Callable
from typing import Any

from fastapi import Query
from pydantic import BaseModel
from sqlalchemy import Select, asc, desc, func, select
from sqlalchemy.orm import Session


class PageParams:
    """FastAPI dependency parsing pagination and sorting query parameters."""

    def __init__(
        self,
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=25, ge=1, le=200),
        sort_by: str | None = Query(default=None),
        sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    ) -> None:
        self.page = page
        self.page_size = page_size
        self.sort_by = sort_by
        self.sort_dir = sort_dir

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginatedResponse[T](BaseModel):
    """Consistent paginated list response envelope."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


def apply_sorting(
    stmt: Select[Any],
    *,
    sort_by: str | None,
    sort_dir: str,
    allowed_columns: dict[str, Any],
    default_order: Any,
) -> Select[Any]:
    """Apply safe whitelisted ORDER BY clause to a SQLAlchemy Select."""
    if sort_by and sort_by in allowed_columns:
        col = allowed_columns[sort_by]
        return stmt.order_by(asc(col) if sort_dir == "asc" else desc(col))
    return stmt.order_by(default_order)


def paginate_query[T](
    db: Session,
    stmt: Select[Any],
    *,
    params: PageParams,
    serializer: Callable[[Any], T] | None = None,
) -> PaginatedResponse[T]:
    """Execute a SQLAlchemy Select with count and page slice."""
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(stmt.offset(params.offset).limit(params.page_size)).all()
    items: list[Any] = [serializer(r) for r in rows] if serializer else list(rows)
    total_pages = max(1, math.ceil(total / params.page_size)) if total > 0 else 1
    return PaginatedResponse(
        items=items,
        total=total,
        page=params.page,
        page_size=params.page_size,
        total_pages=total_pages,
    )
