"""Centralized Return Intelligence Overview Dashboard endpoints."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.analytics import AnalyticsFilterParams, get_analytics_filters
from app.services.dashboard_service import compute_overview_dashboard

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
def read_overview_dashboard(
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_overview_dashboard(db, viewer=current_user, filters=filters)
