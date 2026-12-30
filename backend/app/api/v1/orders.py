"""Customer and order management API routes."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PageParams, PaginatedResponse
from app.core.rbac import require_permissions
from app.models.auth import User
from app.schemas.orders import CustomerCreate, CustomerOut, OrderCreate, OrderOut
from app.services import order_service

router = APIRouter(tags=["orders_and_customers"])


@router.get("/customers", response_model=PaginatedResponse[CustomerOut])
def get_customers(
    params: PageParams = Depends(),
    segment: str | None = None,
    search: str | None = None,
    current_user: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CustomerOut]:
    return order_service.list_customers(
        db, params=params, viewer=current_user, segment=segment, search=search
    )


@router.post("/customers", response_model=CustomerOut, status_code=201)
def post_customer(
    payload: CustomerCreate,
    current_user: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> CustomerOut:
    return order_service.create_customer(db, payload, actor=current_user)


@router.get("/orders", response_model=PaginatedResponse[OrderOut])
def get_orders(
    params: PageParams = Depends(),
    customer_id: uuid.UUID | None = None,
    sales_channel: str | None = None,
    status: str | None = None,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrderOut]:
    return order_service.list_orders(
        db, params=params, customer_id=customer_id, sales_channel=sales_channel, status=status
    )


@router.post("/orders", response_model=OrderOut, status_code=201)
def post_order(
    payload: OrderCreate,
    _: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> OrderOut:
    return order_service.create_order(db, payload)


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order_by_id(
    order_id: uuid.UUID,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> OrderOut:
    return order_service.get_order(db, order_id)
