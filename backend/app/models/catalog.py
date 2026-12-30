"""Catalog, supplier, warehouse, and inventory ORM models."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, UUIDMixin


class ProductCategory(UUIDMixin, TimestampMixin, Base):
    """Product taxonomy category supporting optional parent hierarchy."""

    __tablename__ = "product_categories"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_categories.id", ondelete="SET NULL")
    )
    description: Mapped[str | None] = mapped_column(Text)
    default_return_window_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Brand(UUIDMixin, TimestampMixin, Base):
    """Product brand metadata."""

    __tablename__ = "brands"

    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    country: Mapped[str | None] = mapped_column(String(64))
    quality_tier: Mapped[str] = mapped_column(String(32), default="standard", nullable=False)

    products: Mapped[list["Product"]] = relationship(back_populates="brand")


class Supplier(UUIDMixin, TimestampMixin, Base):
    """Upstream vendor/manufacturer associated with supplied SKUs and batches."""

    __tablename__ = "suppliers"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    contact_email: Mapped[str | None] = mapped_column(String(255))
    region: Mapped[str] = mapped_column(String(64), default="North America", nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    reliability_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("90.00"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    products: Mapped[list["Product"]] = relationship(back_populates="supplier")


class Product(UUIDMixin, TimestampMixin, Base):
    """Sellable SKU linked to category, brand, and supplier."""

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="non_negative_price"),
        CheckConstraint("unit_cost >= 0", name="non_negative_cost"),
        Index("ix_products_cat_brand_sup", "category_id", "brand_id", "supplier_id"),
    )

    sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_categories.id", ondelete="RESTRICT"), nullable=False
    )
    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brands.id", ondelete="RESTRICT"), nullable=False
    )
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False
    )
    batch_code: Mapped[str | None] = mapped_column(String(64), index=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    average_rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), default=Decimal("4.20"), nullable=False
    )
    rating_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(8, 3), default=Decimal("0.500"), nullable=False
    )
    description_accuracy_score: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), default=Decimal("0.90"), nullable=False
    )
    has_sizing_chart: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_returnable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    launch_date: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str | None] = mapped_column(Text)

    category: Mapped["ProductCategory"] = relationship(back_populates="products")
    brand: Mapped["Brand"] = relationship(back_populates="products")
    supplier: Mapped["Supplier"] = relationship(back_populates="products")
    inventory_records: Mapped[list["Inventory"]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class Warehouse(UUIDMixin, TimestampMixin, Base):
    """Fulfillment and reverse-logistics receiving warehouse."""

    __tablename__ = "warehouses"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    capacity_units: Mapped[int] = mapped_column(Integer, default=10000, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    inventory_records: Mapped[list["Inventory"]] = relationship(back_populates="warehouse")


class Inventory(UUIDMixin, TimestampMixin, Base):
    """SKU inventory breakdown across sellable, reserved, quarantine, and damaged stock."""

    __tablename__ = "inventory"
    __table_args__ = (
        UniqueConstraint("product_id", "warehouse_id", name="uq_inventory_product_warehouse"),
        CheckConstraint("available_qty >= 0", name="non_negative_available"),
        CheckConstraint("quarantine_qty >= 0", name="non_negative_quarantine"),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False
    )
    available_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quarantine_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    damaged_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_restocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    product: Mapped["Product"] = relationship(back_populates="inventory_records")
    warehouse: Mapped["Warehouse"] = relationship(back_populates="inventory_records")
