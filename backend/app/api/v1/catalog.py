"""Catalog, supplier, warehouse, and inventory API endpoints."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import PageParams, PaginatedResponse
from app.core.rbac import require_permissions
from app.models.auth import User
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
from app.services import catalog_service, inventory_recovery_service
from app.services.inventory_recovery_service import (
    InventoryRecoveryRequest,
    InventoryRecoveryResponse,
)

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/categories", response_model=list[CategoryOut])
def get_categories(
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[CategoryOut]:
    return catalog_service.list_categories(db)


@router.post("/categories", response_model=CategoryOut, status_code=201)
def post_category(
    payload: CategoryCreate,
    _: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> CategoryOut:
    return catalog_service.create_category(db, payload)


@router.get("/brands", response_model=list[BrandOut])
def get_brands(
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[BrandOut]:
    return catalog_service.list_brands(db)


@router.post("/brands", response_model=BrandOut, status_code=201)
def post_brand(
    payload: BrandCreate,
    _: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> BrandOut:
    return catalog_service.create_brand(db, payload)


@router.get("/suppliers", response_model=list[SupplierOut])
def get_suppliers(
    search: str | None = None,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[SupplierOut]:
    return catalog_service.list_suppliers(db, search=search)


@router.post("/suppliers", response_model=SupplierOut, status_code=201)
def post_supplier(
    payload: SupplierCreate,
    _: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> SupplierOut:
    return catalog_service.create_supplier(db, payload)


@router.get("/products", response_model=PaginatedResponse[ProductOut])
def get_products(
    params: PageParams = Depends(),
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    brand_id: uuid.UUID | None = None,
    supplier_id: uuid.UUID | None = None,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProductOut]:
    return catalog_service.list_products(
        db,
        params=params,
        search=search,
        category_id=category_id,
        brand_id=brand_id,
        supplier_id=supplier_id,
    )


@router.post("/products", response_model=ProductOut, status_code=201)
def post_product(
    payload: ProductCreate,
    _: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> ProductOut:
    return catalog_service.create_product(db, payload)


@router.get("/warehouses", response_model=list[WarehouseOut])
def get_warehouses(
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseOut]:
    return catalog_service.list_warehouses(db)


@router.post("/warehouses", response_model=WarehouseOut, status_code=201)
def post_warehouse(
    payload: WarehouseCreate,
    _: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> WarehouseOut:
    return catalog_service.create_warehouse(db, payload)


@router.get("/inventory", response_model=list[InventoryOut])
def get_inventory(
    product_id: uuid.UUID | None = None,
    warehouse_id: uuid.UUID | None = None,
    _: User = Depends(require_permissions("returns:read")),
    db: Session = Depends(get_db),
) -> list[InventoryOut]:
    return catalog_service.list_inventory(
        db, product_id=product_id, warehouse_id=warehouse_id
    )


@router.put("/inventory", response_model=InventoryOut)
def put_inventory(
    payload: InventoryUpsert,
    _: User = Depends(require_permissions("returns:write")),
    db: Session = Depends(get_db),
) -> InventoryOut:
    return catalog_service.upsert_inventory(db, payload)


@router.post("/inventory/recover", response_model=InventoryRecoveryResponse)
def recover_inventory(
    payload: InventoryRecoveryRequest,
    actor: User = Depends(require_permissions("inspections:write")),
    db: Session = Depends(get_db),
) -> InventoryRecoveryResponse:
    return inventory_recovery_service.apply_inventory_recovery(db, payload=payload, actor=actor)
