"""Return reason taxonomy and text classification endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.reasons import (
    ReasonClassifyRequest,
    ReasonClassifyResponse,
    ReturnReasonCreate,
    ReturnReasonOut,
)
from app.services import reason_taxonomy_service

router = APIRouter(prefix="/reasons", tags=["return_reasons"])


@router.get("", response_model=list[ReturnReasonOut])
def get_return_reasons(
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[ReturnReasonOut]:
    return reason_taxonomy_service.list_return_reasons(db)


@router.post("", response_model=ReturnReasonOut, status_code=201)
def post_return_reason(
    payload: ReturnReasonCreate,
    _: User = Depends(require_permissions("policies:admin")),
    db: Session = Depends(get_db),
) -> ReturnReasonOut:
    return reason_taxonomy_service.create_return_reason(db, payload)


@router.post("/classify", response_model=ReasonClassifyResponse)
def classify_return_reason(
    payload: ReasonClassifyRequest,
    _: User = Depends(require_permissions("returns:read")),
) -> ReasonClassifyResponse:
    return reason_taxonomy_service.classify_reason_text(payload.text)
