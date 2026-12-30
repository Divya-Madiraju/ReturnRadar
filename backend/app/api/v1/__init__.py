"""Version 1 API router aggregating all ReturnRadar domain routers."""

from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.anomalies import router as anomalies_router
from app.api.v1.auth import router as auth_router
from app.api.v1.catalog import router as catalog_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.feedback import router as feedback_router
from app.api.v1.forecasting import router as forecasting_router
from app.api.v1.inspections import router as inspections_router
from app.api.v1.logistics import router as logistics_router
from app.api.v1.ml import router as ml_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.orders import router as orders_router
from app.api.v1.policies import router as policies_router
from app.api.v1.reasons import router as reasons_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.reports import router as reports_router
from app.api.v1.returns import router as returns_router
from app.api.v1.risk import router as risk_router
from app.api.v1.root_causes import router as root_causes_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(anomalies_router)
api_v1_router.include_router(catalog_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(feedback_router)
api_v1_router.include_router(forecasting_router)
api_v1_router.include_router(inspections_router)
api_v1_router.include_router(logistics_router)
api_v1_router.include_router(ml_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(orders_router)
api_v1_router.include_router(policies_router)
api_v1_router.include_router(reasons_router)
api_v1_router.include_router(recommendations_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(returns_router)
api_v1_router.include_router(risk_router)
api_v1_router.include_router(root_causes_router)
