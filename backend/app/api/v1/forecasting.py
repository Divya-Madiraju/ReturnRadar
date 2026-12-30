"""Return volume forecasting endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import require_permissions
from app.ml.forecasting_engine import generate_return_forecast
from app.models.auth import User
from app.models.catalog import ProductCategory
from app.services.auth_service import record_audit_event

router = APIRouter(prefix="/forecasting", tags=["forecasting"])


@router.get("")
def read_forecast(
    granularity: str = Query(default="weekly", pattern="^(daily|weekly|monthly)$"),
    horizon: int = Query(default=8, ge=1, le=30),
    scope_type: str = Query(default="global", pattern="^(global|category|product)$"),
    scope_id: str = Query(default="all"),
    _: User = Depends(require_permissions("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    result = generate_return_forecast(
        db,
        granularity=granularity,
        horizon=horizon,
        scope_type=scope_type,
        scope_id=scope_id,
        persist=False,
    )
    if scope_type == "global":
        cats = db.scalars(select(ProductCategory).order_by(ProductCategory.name)).all()
        cat_forecasts = []
        for cat in cats:
            fc = generate_return_forecast(
                db,
                granularity=granularity,
                horizon=min(horizon, 6),
                scope_type="category",
                scope_id=str(cat.id),
                persist=False,
            )
            cat_forecasts.append(
                {
                    "category_id": str(cat.id),
                    "category": cat.name,
                    "predicted_horizon_total": fc["predicted_horizon_total"],
                    "model_name": fc["model_name"],
                }
            )
        result["category_forecasts"] = cat_forecasts
    return result


@router.post("/run")
def run_and_persist_forecasts(
    horizon: int = Query(default=8, ge=1, le=30),
    actor: User = Depends(require_permissions("ml:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    summaries = {}
    for gran in ("daily", "weekly", "monthly"):
        res = generate_return_forecast(
            db, granularity=gran, horizon=horizon, scope_type="global", scope_id="all", persist=True
        )
        summaries[gran] = {
            "model_name": res["model_name"],
            "predicted_horizon_total": res["predicted_horizon_total"],
            "smape_pct": res["metrics"]["smape_pct"],
        }
    record_audit_event(
        db,
        actor_user_id=actor.id,
        action="ml.forecasts_generated",
        entity_type="forecasting_result",
        entity_id="global",
        details=summaries,
    )
    db.commit()
    return {"status": "completed", "summaries": summaries}
