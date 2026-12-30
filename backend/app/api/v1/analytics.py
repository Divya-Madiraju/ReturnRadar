"""Analytics router package exposing shared filter metadata."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.analytics import (
    AnalyticsFilterParams,
    FilterOptionsResponse,
    get_analytics_filters,
)
from app.services.analytics_filters import get_filter_options
from app.services.reason_analytics import compute_reason_analytics

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/filters", response_model=FilterOptionsResponse)
def read_filter_options(
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> FilterOptionsResponse:
    return get_filter_options(db)


@router.get("/reasons")
def read_reason_analytics(
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_reason_analytics(db, filters)
