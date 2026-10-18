import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from finpilot_ai_backend.application.errors import (
    AIProviderError,
    AIProviderTimeout,
    ServiceUnavailable,
)
from finpilot_ai_backend.domain.errors import DomainError, TransactionNotFound

logger = logging.getLogger(__name__)


def register_error_handlers(app: FastAPI) -> None:
    async def handle(request: Request, exc: Exception) -> JSONResponse:
        headers = {"X-Request-ID": request.state.request_id}
        if isinstance(exc, HTTPException):
            status, code, message = exc.status_code, "http_error", str(exc.detail)
            if exc.headers:
                headers.update(exc.headers)
        elif isinstance(exc, RequestValidationError):
            # Pydantic errors can embed the entire input, including private data.
            status, code, message = 422, "validation_error", "Request validation failed."
        elif isinstance(exc, DomainError):
            status, code, message = 422, "domain_error", str(exc)
        elif isinstance(exc, TransactionNotFound):
            status, code, message = 404, "not_found", str(exc)
        elif isinstance(exc, AIProviderTimeout):
            status, code, message = 504, "ai_timeout", str(exc)
        elif isinstance(exc, AIProviderError):
            status, code, message = 502, "ai_provider_error", str(exc)
        elif isinstance(exc, ServiceUnavailable):
            status, code, message = 503, "service_unavailable", str(exc)
        elif isinstance(exc, SQLAlchemyError):
            status, code, message = 503, "database_unavailable", "Database is unavailable."
        else:
            status, code, message = 500, "internal_error", "An unexpected error occurred."
        if status >= 500:
            logger.error("request_failed code=%s request_id=%s", code, request.state.request_id)
        return JSONResponse(
            status_code=status,
            headers=headers,
            content={
                "error": {"code": code, "message": message, "request_id": request.state.request_id},
            },
        )

    for exception_type in (
        HTTPException,
        RequestValidationError,
        DomainError,
        TransactionNotFound,
        AIProviderTimeout,
        AIProviderError,
        ServiceUnavailable,
        SQLAlchemyError,
        Exception,
    ):
        app.add_exception_handler(exception_type, handle)
