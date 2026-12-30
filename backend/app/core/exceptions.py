"""Structured domain exceptions and FastAPI error response handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.logging import correlation_id_var


class DomainError(Exception):
    """Base application domain exception mapped to HTTP JSON errors."""

    status_code = 400
    error_code = "domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class DomainNotFoundError(DomainError):
    status_code = 404
    error_code = "not_found"


class DomainConflictError(DomainError):
    status_code = 409
    error_code = "conflict"


class DomainValidationError(DomainError):
    status_code = 422
    error_code = "validation_error"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach domain exception handlers producing consistent JSON error envelopes."""

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_code,
                "detail": exc.message,
                "path": str(request.url.path),
                "correlation_id": correlation_id_var.get("-"),
            },
        )
