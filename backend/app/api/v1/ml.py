"""Machine learning return probability prediction, training, and benchmark endpoints."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.ml.evaluation_charts import (
    ChartName,
    generate_all_ml_evaluation_charts,
    get_or_generate_chart_path,
)
from app.ml.return_predictor import train_and_benchmark_return_models
from app.models.auth import User
from app.services.auth_service import record_audit_event
from app.services.ml_prediction_service import (
    get_model_benchmark,
    predict_return_risk,
    score_catalog_and_recent_orders,
)

router = APIRouter(prefix="/ml", tags=["machine_learning"])


class ReturnRiskPredictRequest(BaseModel):
    product_id: uuid.UUID
    customer_id: uuid.UUID | None = None
    order_quantity: int = Field(default=1, ge=1, le=50)
    delivery_duration_days: int = Field(default=3, ge=0, le=60)
    discount_ratio: float = Field(default=0.0, ge=0.0, le=0.9)
    shipping_cost: float = Field(default=7.5, ge=0.0)
    sales_channel: str = "web_store"
    shipping_carrier: str = "FastShip"
    payment_method: str = "card"
    persist: bool = True


@router.get("/benchmark")
def read_model_benchmark(
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return get_model_benchmark(db)


@router.post("/train")
def retrain_models(
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    meta = train_and_benchmark_return_models(db)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="ml.models_retrained",
        entity_type="ml_model",
        entity_id=meta["selected_model"],
        details={"model_version": meta["model_version"]},
    )
    db.commit()
    return meta


@router.post("/predict")
def predict_single_return_risk(
    payload: ReturnRiskPredictRequest,
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return predict_return_risk(
        db,
        product_id=payload.product_id,
        customer_id=payload.customer_id,
        order_quantity=payload.order_quantity,
        delivery_duration_days=payload.delivery_duration_days,
        discount_ratio=payload.discount_ratio,
        shipping_cost=payload.shipping_cost,
        sales_channel=payload.sales_channel,
        shipping_carrier=payload.shipping_carrier,
        payment_method=payload.payment_method,
        persist=payload.persist,
    )


@router.get("/predictions")
def read_risk_rankings(
    limit_orders: int = Query(default=25, ge=1, le=100),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return score_catalog_and_recent_orders(db, limit_orders=limit_orders)


@router.post("/charts/generate")
def render_evaluation_charts(
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    summary = generate_all_ml_evaluation_charts(db)
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="ml.evaluation_charts_generated",
        entity_type="ml_charts",
        entity_id="all",
        details={"selected_model": summary["selected_model"]},
    )
    db.commit()
    return summary


@router.get("/charts/{chart_name}")
def download_evaluation_chart(
    chart_name: ChartName,
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> FileResponse:
    path = get_or_generate_chart_path(db, chart_name)
    return FileResponse(path, media_type="image/png", filename=path.name)
