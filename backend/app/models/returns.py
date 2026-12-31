"""Return lifecycle, reasons, refunds, replacements, and exchanges ORM models."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")

RETURN_STATUSES = (
    "Requested",
    "Under Review",
    "Approved",
    "Rejected",
    "Pickup Scheduled",
    "In Transit",
    "Received",
    "Inspection Pending",
    "Refund Processing",
    "Completed",
)


class ReturnReason(UUIDMixin, TimestampMixin, Base):
    """Standardized return reason taxonomy (Module 2)."""

    __tablename__ = "return_reasons"

    code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    category_group: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    owner_domain: Mapped[str] = mapped_column(String(48), default="operations", nullable=False)
    is_preventable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class ReturnRequest(UUIDMixin, TimestampMixin, Base):
    """Customer return request tracked through the 10-stage workflow."""

    __tablename__ = "return_requests"
    __table_args__ = (
        Index("ix_return_requests_status_req", "status", "requested_at"),
        Index("ix_return_requests_customer_req", "customer_id", "requested_at"),
        Index("ix_return_requests_order_status", "order_id", "status"),
    )

    return_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )
    primary_reason_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_reasons.id", ondelete="SET NULL"), index=True
    )
    assigned_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(32), default="Requested", nullable=False, index=True
    )
    resolution_type: Mapped[str] = mapped_column(
        String(32), default="refund", nullable=False, index=True
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processing_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    policy_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    policy_override_reason: Mapped[str | None] = mapped_column(String(255))
    documentation_files: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONType)
    status_history: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONType)
    notes: Mapped[str | None] = mapped_column(Text)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    items: Mapped[list["ReturnItem"]] = relationship(
        back_populates="return_request", cascade="all, delete-orphan"
    )
    refunds: Mapped[list["Refund"]] = relationship(
        back_populates="return_request", cascade="all, delete-orphan"
    )
    replacements: Mapped[list["Replacement"]] = relationship(
        back_populates="return_request", cascade="all, delete-orphan"
    )
    exchanges: Mapped[list["Exchange"]] = relationship(
        back_populates="return_request", cascade="all, delete-orphan"
    )


class ReturnItem(UUIDMixin, TimestampMixin, Base):
    """Line item included in a return request with financial recovery metadata."""

    __tablename__ = "return_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="positive_return_item_qty"),
        Index("ix_return_items_product_reason", "product_id", "reason_id"),
        Index("ix_return_items_request_product", "return_request_id", "product_id"),
    )

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    reason_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_reasons.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    condition_reported: Mapped[str] = mapped_column(
        String(48), default="unopened", nullable=False
    )
    batch_code: Mapped[str | None] = mapped_column(String(64), index=True)
    recovery_value: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    processing_cost: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    restocked_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    return_request: Mapped["ReturnRequest"] = relationship(back_populates="items")


class Refund(UUIDMixin, TimestampMixin, Base):
    """Refund financial record separating gross payout, fees, and reverse logistics costs."""

    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="non_negative_refund_amount"),
        Index("ix_refunds_request_status", "return_request_id", "status"),
        Index("ix_refunds_status_processed", "status", "processed_at"),
    )

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    refund_method: Mapped[str] = mapped_column(
        String(32), default="original_payment", nullable=False
    )
    restocking_fee: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    shipping_deducted: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    processing_cost: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("4.50"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    reference_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)

    return_request: Mapped["ReturnRequest"] = relationship(back_populates="refunds")


class Replacement(UUIDMixin, TimestampMixin, Base):
    """Replacement fulfillment record tied to a return request."""

    __tablename__ = "replacements"

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    replacement_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    fulfillment_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    return_request: Mapped["ReturnRequest"] = relationship(back_populates="replacements")


class Exchange(UUIDMixin, TimestampMixin, Base):
    """Variant or cross-SKU exchange record linked to a return request."""

    __tablename__ = "exchanges"

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    new_product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    price_difference: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    return_request: Mapped["ReturnRequest"] = relationship(back_populates="exchanges")
