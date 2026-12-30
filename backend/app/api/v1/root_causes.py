"""Root cause analysis REST API supporting global filters and SKU drilldowns."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.models.auth import User
from app.models.catalog import Product
from app.schemas.analytics import AnalyticsFilterParams, get_analytics_filters
from app.services.root_cause_service import compute_root_cause_analysis

router = APIRouter(prefix="/root-causes", tags=["root_causes"])


@router.get("")
def read_root_cause_analysis(
    filters: AnalyticsFilterParams = Depends(get_analytics_filters),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return compute_root_cause_analysis(db, filters)


@router.get("/products/{product_id}")
def read_product_root_causes(
    product_id: uuid.UUID,
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    prod = db.get(Product, product_id)
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    analysis = compute_root_cause_analysis(db, AnalyticsFilterParams(product_id=product_id))
    return {
        "product": {
            "id": str(prod.id),
            "sku": prod.sku,
            "name": prod.name,
            "has_sizing_chart": prod.has_sizing_chart,
            "description_accuracy_score": float(prod.description_accuracy_score),
            "batch_code": prod.batch_code,
        },
        "analysis": analysis,
    }
