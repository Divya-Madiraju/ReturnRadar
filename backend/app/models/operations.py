"""Return policies, QC inspections, product defects, and reverse logistics ORM models."""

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
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")


class ReturnPolicy(UUIDMixin, TimestampMixin, Base):
    """Configurable global, category-level, or product-level return policy."""

    __tablename__ = "return_policies"
    __table_args__ = (CheckConstraint("return_window_days >= 0", name="non_negative_window"),)

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    scope: Mapped[str] = mapped_column(String(32), default="global", nullable=False, index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("product_categories.id", ondelete="CASCADE"),
        index=True,
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    return_window_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    allow_refund: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_exchange: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allow_replacement: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    restocking_fee_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), nullable=False
    )
    required_condition: Mapped[str] = mapped_column(
        String(48), default="original_packaging", nullable=False
    )
    active_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    versions: Mapped[list["PolicyVersion"]] = relationship(
        back_populates="policy", cascade="all, delete-orphan"
    )


class PolicyVersion(UUIDMixin, TimestampMixin, Base):
    """Immutable historical snapshot of return policy edits."""

    __tablename__ = "policy_versions"
    __table_args__ = (
        UniqueConstraint("policy_id", "version_number", name="uq_policy_version_num"),
    )

    policy_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_policies.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    changed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    change_reason: Mapped[str | None] = mapped_column(String(255))

    policy: Mapped["ReturnPolicy"] = relationship(back_populates="versions")


class PolicyViolation(UUIDMixin, TimestampMixin, Base):
    """Logged policy exception or violation triggered during return evaluation."""

    __tablename__ = "policy_violations"

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    policy_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("return_policies.id", ondelete="SET NULL")
    )
    violation_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ProductInspection(UUIDMixin, TimestampMixin, Base):
    """Warehouse quality-control inspection record for a returned product."""

    __tablename__ = "product_inspections"
    __table_args__ = (Index("ix_inspections_grade_decision", "condition_grade", "qc_decision"),)

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    return_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    inspector_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    condition_grade: Mapped[str] = mapped_column(String(32), nullable=False)
    qc_decision: Mapped[str] = mapped_column(String(32), nullable=False)
    restock_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    repair_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disposal_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recovery_estimate: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    photo_paths: Mapped[list[str] | None] = mapped_column(JSONType)
    notes: Mapped[str | None] = mapped_column(Text)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    defects: Mapped[list["ProductDefect"]] = relationship(
        back_populates="inspection", cascade="all, delete-orphan"
    )


class ProductDefect(UUIDMixin, TimestampMixin, Base):
    """Specific manufacturing, transit, or packaging defect recorded during inspection."""

    __tablename__ = "product_defects"
    __table_args__ = (Index("ix_product_defects_sup_batch", "supplier_id", "batch_code"),)

    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False
    )
    inspection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("product_inspections.id", ondelete="SET NULL")
    )
    defect_code: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="medium", nullable=False)
    batch_code: Mapped[str | None] = mapped_column(String(64), index=True)
    description: Mapped[str | None] = mapped_column(Text)

    inspection: Mapped["ProductInspection | None"] = relationship(back_populates="defects")


class ReturnShipment(UUIDMixin, TimestampMixin, Base):
    """Reverse logistics pickup, carrier tracking, and warehouse receiving record."""

    __tablename__ = "return_shipments"
    __table_args__ = (Index("ix_return_shipments_courier_status", "courier", "status"),)

    return_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("return_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("warehouses.id", ondelete="SET NULL")
    )
    tracking_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    courier: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pickup_scheduled", nullable=False)
    pickup_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pickup_failed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(255))
    shipping_cost: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    reverse_logistics_cost: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    transit_hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
