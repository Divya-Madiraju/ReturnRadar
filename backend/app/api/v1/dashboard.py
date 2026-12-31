"""Centralized Return Intelligence Overview Dashboard endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.core.redis_client import cache_client, make_cache_key
from app.models.auth import User
from app.schemas.analytics import AnalyticsFilterParams, get_analytics_filters
from app.services.dashboard_service import compute_overview_dashboard

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
def read_overview_dashboard(
    response: Response,
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    current_user: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    role_scope = current_user.role.name if current_user.role else "anon"
    cache_key = make_cache_key(
        "analytics:overview",
        {"filters": filters.model_dump(mode="json"), "role": role_scope},
    )
    payload, hit = cache_client.get_or_set_json(
        cache_key,
        lambda: compute_overview_dashboard(db, viewer=current_user, filters=filters),
    )
    response.headers["X-Cache"] = "HIT" if hit else "MISS"
    return dict(payload)
