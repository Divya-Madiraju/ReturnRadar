"""FastAPI application entry point for ReturnRadar."""

import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_v1_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, correlation_id_var, get_logger
from app.core.rate_limit import RateLimiter, RateLimitMiddleware
from app.services.scheduler_service import AutomationScheduler

logger = get_logger("returnradar.app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application runtime directories and logging on startup."""
    settings = getattr(app.state, "settings", None) or get_settings()
    configure_logging("DEBUG" if settings.debug else "INFO")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.artifacts_dir.mkdir(parents=True, exist_ok=True)
    scheduler = AutomationScheduler(interval_seconds=900)
    app.state.scheduler = scheduler
    if settings.environment != "test":
        scheduler.start()
    logger.info("ReturnRadar API initialized in %s environment", settings.environment)
    yield
    await scheduler.stop()
    logger.info("ReturnRadar API shutting down")


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = custom_settings or get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-Powered Product Return Analytics and Return Intelligence Platform"
        ),
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(
        RateLimitMiddleware,
        limiter=RateLimiter(limit_per_minute=settings.rate_limit_per_minute),
    )

    @app.middleware("http")
    async def attach_correlation_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
        token = correlation_id_var.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = req_id
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault(
                "Referrer-Policy", "strict-origin-when-cross-origin"
            )
            response.headers.setdefault(
                "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
            )
            path = request.url.path
            if path.startswith(f"{settings.api_v1_prefix}/auth") or path.startswith(
                f"{settings.api_v1_prefix}/admin"
            ):
                response.headers.setdefault("Cache-Control", "no-store")
                response.headers.setdefault("Pragma", "no-cache")
            return response
        finally:
            correlation_id_var.reset(token)

    @app.get("/health", tags=["system"])
    @app.get(f"{settings.api_v1_prefix}/health", tags=["system"])
    def health_check() -> dict[str, str]:
        return {
            "status": "healthy",
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
        }

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
