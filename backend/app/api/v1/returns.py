"""Return request management, filtering, and lifecycle transition endpoints."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PageParams, PaginatedResponse
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.returns import ReturnRequestCreate, ReturnRequestOut, ReturnStatusTransition
from app.services import return_service

router = APIRouter(prefix="/returns", tags=["returns"])


@router.get("", response_model=PaginatedResponse[ReturnRequestOut])
def get_returns(
    params: PageParams = Depends(),
    status: str | None = None,
    reason_code: str | None = None,
    customer_id: uuid.UUID | None = None,
    product_id: uuid.UUID | None = None,
    search: str | None = None,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ReturnRequestOut]:
    return return_service.list_return_requests(
        db,
        params=params,
        status=status,
        reason_code=reason_code,
        customer_id=customer_id,
        product_id=product_id,
        search=search,
    )


@router.post("", response_model=ReturnRequestOut, status_code=201)
def post_return(
    payload: ReturnRequestCreate,
    actor: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ReturnRequestOut:
    return return_service.create_return_request(db, payload, actor=actor)


@router.get("/{return_id}", response_model=ReturnRequestOut)
def get_return_detail(
    return_id: uuid.UUID,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> ReturnRequestOut:
    return return_service.get_return_request(db, return_id)


@router.post("/{return_id}/transition", response_model=ReturnRequestOut)
def post_return_transition(
    return_id: uuid.UUID,
    payload: ReturnStatusTransition,
    actor: User = Depends(require_permissions("returns:approve")),
    db: Session = Depends(get_db),
) -> ReturnRequestOut:
    return return_service.transition_return_request(
        db, return_id=return_id, payload=payload, actor=actor
    )
