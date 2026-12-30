"""Customer and order management service with PII masking and delivery calculations."""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import DomainConflictError, DomainNotFoundError
from app.core.pagination import PageParams, PaginatedResponse, apply_sorting, paginate_query
from app.core.rbac import apply_customer_pii_policy, get_role_permissions
from app.models.auth import User
from app.models.catalog import Product
from app.models.orders import Customer, Order, OrderItem
from app.schemas.orders import CustomerCreate, CustomerOut, OrderCreate, OrderOut


def _serialize_customer(customer: Customer, viewer: User) -> CustomerOut:
    role_name = viewer.role.name if viewer.role else "viewer"
    perms = get_role_permissions(role_name, viewer)
    raw = CustomerOut.model_validate(customer).model_dump()
    sanitized = apply_customer_pii_policy(raw, perms)
    return CustomerOut(**sanitized)


def create_customer(db: Session, payload: CustomerCreate, actor: User) -> CustomerOut:
    if db.scalar(select(Customer).where(Customer.external_ref == payload.external_ref)):
        raise DomainConflictError(f"Customer '{payload.external_ref}' already exists")
    if db.scalar(select(Customer).where(Customer.email == payload.email.lower())):
        raise DomainConflictError(f"Customer email '{payload.email}' already exists")

    cust = Customer(
        **payload.model_dump(exclude={"email"}),
        email=payload.email.lower(),
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return _serialize_customer(cust, actor)


def list_customers(
    db: Session,
    *,
    params: PageParams,
    viewer: User,
    segment: str | None = None,
    search: str | None = None,
) -> PaginatedResponse[CustomerOut]:
    stmt = select(Customer)
    if segment:
        stmt = stmt.where(Customer.segment == segment)
    if search:
        stmt = stmt.where(
            Customer.full_name.ilike(f"%{search}%") | Customer.external_ref.ilike(f"%{search}%")
        )
    stmt = apply_sorting(
        stmt,
        sort_by=params.sort_by,
        sort_dir=params.sort_dir,
        allowed_columns={
            "full_name": Customer.full_name,
            "lifetime_value": Customer.lifetime_value,
            "created_at": Customer.created_at,
        },
        default_order=Customer.created_at.desc(),
    )
    return paginate_query(
        db, stmt, params=params, serializer=lambda c: _serialize_customer(c, viewer)
    )


def create_order(db: Session, payload: OrderCreate) -> OrderOut:
    if db.scalar(select(Order).where(Order.order_number == payload.order_number)):
        raise DomainConflictError(f"Order '{payload.order_number}' already exists")

    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise DomainNotFoundError("Customer not found")

    delivery_days: int | None = None
    if payload.delivered_at and payload.order_date:
        delta = payload.delivered_at - payload.order_date
        delivery_days = max(0, delta.days)

    total_amount = Decimal("0.00")
    total_discount = Decimal("0.00")
    order_items: list[OrderItem] = []

    for item in payload.items:
        product = db.get(Product, item.product_id)
        if product is None:
            raise DomainNotFoundError(f"Product '{item.product_id}' not found")
        price = item.unit_price if item.unit_price is not None else product.unit_price
        line_total = max(Decimal("0.00"), price * item.quantity - item.discount_amount)
        total_amount += line_total
        total_discount += item.discount_amount
        order_items.append(
            OrderItem(
                product_id=product.id,
                quantity=item.quantity,
                unit_price=price,
                discount_amount=item.discount_amount,
                line_total=line_total,
                size_ordered=item.size_ordered,
                color_ordered=item.color_ordered,
            )
        )

    order = Order(
        order_number=payload.order_number,
        customer_id=customer.id,
        warehouse_id=payload.warehouse_id,
        sales_channel=payload.sales_channel,
        shipping_carrier=payload.shipping_carrier,
        order_date=payload.order_date,
        shipped_at=payload.shipped_at,
        delivered_at=payload.delivered_at,
        delivery_duration_days=delivery_days,
        total_amount=total_amount,
        discount_amount=total_discount,
        shipping_cost=payload.shipping_cost,
        status=payload.status,
        payment_method=payload.payment_method,
        items=order_items,
    )
    customer.lifetime_value = Decimal(customer.lifetime_value) + total_amount
    db.add(order)
    db.commit()

    loaded = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order.id)
    )
    assert loaded is not None
    return OrderOut.model_validate(loaded)


def list_orders(
    db: Session,
    *,
    params: PageParams,
    customer_id: uuid.UUID | None = None,
    sales_channel: str | None = None,
    status: str | None = None,
) -> PaginatedResponse[OrderOut]:
    stmt = select(Order).options(selectinload(Order.items))
    if customer_id:
        stmt = stmt.where(Order.customer_id == customer_id)
    if sales_channel:
        stmt = stmt.where(Order.sales_channel == sales_channel)
    if status:
        stmt = stmt.where(Order.status == status)

    stmt = apply_sorting(
        stmt,
        sort_by=params.sort_by,
        sort_dir=params.sort_dir,
        allowed_columns={
            "order_date": Order.order_date,
            "total_amount": Order.total_amount,
            "order_number": Order.order_number,
        },
        default_order=Order.order_date.desc(),
    )
    return paginate_query(db, stmt, params=params, serializer=OrderOut.model_validate)


def get_order(db: Session, order_id: uuid.UUID) -> OrderOut:
    order = db.scalar(select(Order).options(selectinload(Order.items)).where(Order.id == order_id))
    if order is None:
        raise DomainNotFoundError("Order not found")
    return OrderOut.model_validate(order)
