"""Return request management, filtering, and lifecycle transition endpoints."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import DomainNotFoundError
from app.core.pagination import PageParams, PaginatedResponse
from app.core.rbac import require_permissions
from app.models.auth import User
from app.models.returns import ReturnRequest
from app.schemas.returns import (
    ExchangeCreate,
    ExchangeOut,
    RefundCreate,
    RefundOut,
    ReplacementCreate,
    ReplacementOut,
    ReturnRequestCreate,
    ReturnRequestOut,
    ReturnStatusTransition,
)
from app.services import refund_service, resolution_service, return_service, upload_service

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


@router.get("/{return_id}/refunds", response_model=list[RefundOut])
def get_return_refunds(
    return_id: uuid.UUID,
    _: User = Depends(require_permissions("financials:read")),
    db: Session = Depends(get_db),
) -> list[RefundOut]:
    return refund_service.list_refunds(db, return_id=return_id)


@router.post("/{return_id}/refunds", response_model=RefundOut, status_code=201)
def post_return_refund(
    return_id: uuid.UUID,
    payload: RefundCreate,
    actor: User = Depends(require_permissions("returns:approve")),
    db: Session = Depends(get_db),
) -> RefundOut:
    return refund_service.process_refund(db, return_id=return_id, payload=payload, actor=actor)


@router.get("/{return_id}/replacements", response_model=list[ReplacementOut])
def get_return_replacements(
    return_id: uuid.UUID,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[ReplacementOut]:
    return resolution_service.list_replacements(db, return_id=return_id)


@router.post("/{return_id}/replacements", response_model=ReplacementOut, status_code=201)
def post_return_replacement(
    return_id: uuid.UUID,
    payload: ReplacementCreate,
    actor: User = Depends(require_permissions("returns:approve")),
    db: Session = Depends(get_db),
) -> ReplacementOut:
    return resolution_service.create_replacement(
        db, return_id=return_id, payload=payload, actor=actor
    )


@router.get("/{return_id}/exchanges", response_model=list[ExchangeOut])
def get_return_exchanges(
    return_id: uuid.UUID,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[ExchangeOut]:
    return resolution_service.list_exchanges(db, return_id=return_id)


@router.post("/{return_id}/exchanges", response_model=ExchangeOut, status_code=201)
def post_return_exchange(
    return_id: uuid.UUID,
    payload: ExchangeCreate,
    actor: User = Depends(require_permissions("returns:approve")),
    db: Session = Depends(get_db),
) -> ExchangeOut:
    return resolution_service.create_exchange(
        db, return_id=return_id, payload=payload, actor=actor
    )


@router.get("/{return_id}/documents")
def get_return_documents(
    return_id: uuid.UUID,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    req = db.get(ReturnRequest, return_id)
    if req is None:
        raise DomainNotFoundError("Return request not found")
    return list(req.documentation_files or [])


@router.post("/{return_id}/documents", status_code=201)
async def upload_return_document(
    return_id: uuid.UUID,
    file: UploadFile = File(...),
    actor: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return await upload_service.attach_return_document(
        db, return_id=return_id, file=file, actor=actor
    )
