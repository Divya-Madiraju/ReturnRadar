"""Analytics router package exposing shared filter metadata."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.analytics import FilterOptionsResponse
from app.services.analytics_filters import get_filter_options

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/filters", response_model=FilterOptionsResponse)
def read_filter_options(
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> FilterOptionsResponse:
    return get_filter_options(db)
