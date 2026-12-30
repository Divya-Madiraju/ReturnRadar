"""Catalog, supplier, warehouse, and inventory service layer."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import DomainConflictError, DomainNotFoundError
from app.core.pagination import PageParams, PaginatedResponse, apply_sorting, paginate_query
from app.models.catalog import Brand, Inventory, Product, ProductCategory, Supplier, Warehouse
from app.schemas.catalog import (
    BrandCreate,
    BrandOut,
    CategoryCreate,
    CategoryOut,
    InventoryOut,
    InventoryUpsert,
    ProductCreate,
    ProductOut,
    SupplierCreate,
    SupplierOut,
    WarehouseCreate,
    WarehouseOut,
)


def create_category(db: Session, payload: CategoryCreate) -> CategoryOut:
    existing = db.scalar(select(ProductCategory).where(ProductCategory.slug == payload.slug))
    if existing:
        raise DomainConflictError(f"Category slug '{payload.slug}' already exists")
    cat = ProductCategory(**payload.model_dump())
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return CategoryOut.model_validate(cat)


def list_categories(db: Session) -> list[CategoryOut]:
    rows = db.scalars(select(ProductCategory).order_by(ProductCategory.name.asc())).all()
    return [CategoryOut.model_validate(r) for r in rows]


def create_brand(db: Session, payload: BrandCreate) -> BrandOut:
    existing = db.scalar(select(Brand).where(Brand.slug == payload.slug))
    if existing:
        raise DomainConflictError(f"Brand slug '{payload.slug}' already exists")
    brand = Brand(**payload.model_dump())
    db.add(brand)
    db.commit()
    db.refresh(brand)
    return BrandOut.model_validate(brand)


def list_brands(db: Session) -> list[BrandOut]:
    rows = db.scalars(select(Brand).order_by(Brand.name.asc())).all()
    return [BrandOut.model_validate(r) for r in rows]


def create_supplier(db: Session, payload: SupplierCreate) -> SupplierOut:
    existing = db.scalar(select(Supplier).where(Supplier.code == payload.code))
    if existing:
        raise DomainConflictError(f"Supplier code '{payload.code}' already exists")
    sup = Supplier(**payload.model_dump())
    db.add(sup)
    db.commit()
    db.refresh(sup)
    return SupplierOut.model_validate(sup)


def list_suppliers(db: Session, search: str | None = None) -> list[SupplierOut]:
    stmt = select(Supplier)
    if search:
        stmt = stmt.where(Supplier.name.ilike(f"%{search}%"))
    rows = db.scalars(stmt.order_by(Supplier.name.asc())).all()
    return [SupplierOut.model_validate(r) for r in rows]


def create_product(db: Session, payload: ProductCreate) -> ProductOut:
    if db.scalar(select(Product).where(Product.sku == payload.sku)):
        raise DomainConflictError(f"SKU '{payload.sku}' already exists")
    if not db.get(ProductCategory, payload.category_id):
        raise DomainNotFoundError("Product category not found")
    if not db.get(Brand, payload.brand_id):
        raise DomainNotFoundError("Brand not found")
    if not db.get(Supplier, payload.supplier_id):
        raise DomainNotFoundError("Supplier not found")

    prod = Product(**payload.model_dump())
    db.add(prod)
    db.commit()
    db.refresh(prod)
    return ProductOut.model_validate(prod)


def list_products(
    db: Session,
    *,
    params: PageParams,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    brand_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
) -> PaginatedResponse[ProductOut]:
    stmt = select(Product)
    if search:
        stmt = stmt.where(Product.name.ilike(f"%{search}%") | Product.sku.ilike(f"%{search}%"))
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    if brand_id:
        stmt = stmt.where(Product.brand_id == brand_id)
    if supplier_id:
        stmt = stmt.where(Product.supplier_id == supplier_id)

    stmt = apply_sorting(
        stmt,
        sort_by=params.sort_by,
        sort_dir=params.sort_dir,
        allowed_columns={
            "name": Product.name,
            "sku": Product.sku,
            "unit_price": Product.unit_price,
            "average_rating": Product.average_rating,
            "created_at": Product.created_at,
        },
        default_order=Product.created_at.desc(),
    )
    return paginate_query(db, stmt, params=params, serializer=ProductOut.model_validate)


def create_warehouse(db: Session, payload: WarehouseCreate) -> WarehouseOut:
    if db.scalar(select(Warehouse).where(Warehouse.code == payload.code)):
        raise DomainConflictError(f"Warehouse code '{payload.code}' already exists")
    wh = Warehouse(**payload.model_dump())
    db.add(wh)
    db.commit()
    db.refresh(wh)
    return WarehouseOut.model_validate(wh)


def list_warehouses(db: Session) -> list[WarehouseOut]:
    rows = db.scalars(select(Warehouse).order_by(Warehouse.name.asc())).all()
    return [WarehouseOut.model_validate(r) for r in rows]


def upsert_inventory(db: Session, payload: InventoryUpsert) -> InventoryOut:
    if not db.get(Product, payload.product_id):
        raise DomainNotFoundError("Product not found")
    if not db.get(Warehouse, payload.warehouse_id):
        raise DomainNotFoundError("Warehouse not found")

    record = db.scalar(
        select(Inventory).where(
            Inventory.product_id == payload.product_id,
            Inventory.warehouse_id == payload.warehouse_id,
        )
    )
    if record is None:
        record = Inventory(**payload.model_dump(), last_restocked_at=datetime.now(UTC))
        db.add(record)
    else:
        record.available_qty = payload.available_qty
        record.reserved_qty = payload.reserved_qty
        record.quarantine_qty = payload.quarantine_qty
        record.damaged_qty = payload.damaged_qty
        record.last_restocked_at = datetime.now(UTC)

    db.commit()
    db.refresh(record)
    return InventoryOut.model_validate(record)


def list_inventory(
    db: Session, *, product_id: uuid.UUID | None = None, warehouse_id: uuid.UUID | None = None
) -> list[InventoryOut]:
    stmt = select(Inventory)
    if product_id:
        stmt = stmt.where(Inventory.product_id == product_id)
    if warehouse_id:
        stmt = stmt.where(Inventory.warehouse_id == warehouse_id)
    rows = db.scalars(stmt).all()
    return [InventoryOut.model_validate(r) for r in rows]
