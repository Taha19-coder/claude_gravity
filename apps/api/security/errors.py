"""Error handling utilities for TwinForge.

Provides standardized error responses, exception handlers,
and audit logging for security-relevant errors.
"""

import logging
import traceback
from typing import Optional, Dict, Any
from datetime import datetime, timezone

from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class TwinForgeError(Exception):
    """Base exception for TwinForge application errors."""

    def __init__(
        self,
        message: str,
        error_code: str = "internal_error",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class SecurityError(TwinForgeError):
    """Raised for security policy violations."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="security_violation",
            status_code=403,
            details=details,
        )


class ValidationError(TwinForgeError):
    """Raised for input validation errors."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="validation_error",
            status_code=400,
            details=details,
        )


class NotFoundError(TwinForgeError):
    """Raised when a resource is not found."""

    def __init__(
        self,
        resource: str,
        resource_id: str,
    ):
        super().__init__(
            message=f"{resource} with id '{resource_id}' not found",
            error_code="not_found",
            status_code=404,
            details={"resource": resource, "resource_id": resource_id},
        )


class ConflictError(TwinForgeError):
    """Raised when a resource conflict occurs."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            error_code="conflict",
            status_code=409,
            details=details,
        )


class ErrorResponse(BaseModel):
    """Standardized error response model."""

    error: str
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: str
    request_id: Optional[str] = None


def create_error_response(
    error: TwinForgeError,
    request_id: Optional[str] = None,
) -> JSONResponse:
    """Create a standardized JSON error response.

    Args:
        error: The TwinForgeError instance.
        request_id: Optional request ID for tracing.

    Returns:
        JSONResponse with standardized error format.
    """
    response = ErrorResponse(
        error=error.error_code,
        error_code=error.error_code,
        message=error.message,
        details=error.details,
        timestamp=datetime.now(timezone.utc).isoformat(),
        request_id=request_id,
    )
    return JSONResponse(
        status_code=error.status_code,
        content=response.model_dump(),
    )


async def twinforge_exception_handler(
    request: Request,
    exc: TwinForgeError,
) -> JSONResponse:
    """FastAPI exception handler for TwinForgeError.

    Args:
        request: The incoming request.
        exc: The TwinForgeError exception.

    Returns:
        JSONResponse with standardized error format.
    """
    request_id = request.headers.get("x-request-id")
    logger.warning(
        f"TwinForgeError: {exc.error_code} - {exc.message} "
        f"(path={request.url.path}, method={request.method})"
    )
    return create_error_response(exc, request_id)


async def generic_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """FastAPI exception handler for unhandled exceptions.

    Logs the full traceback and returns a generic error response
    without exposing internal details.

    Args:
        request: The incoming request.
        exc: The unhandled exception.

    Returns:
        JSONResponse with generic error format.
    """
    request_id = request.headers.get("x-request-id")
    logger.error(
        f"Unhandled exception: {type(exc).__name__}: {exc} "
        f"(path={request.url.path}, method={request.method})\n"
        f"{traceback.format_exc()}"
    )
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="internal_server_error",
            error_code="internal_server_error",
            message="An internal server error occurred",
            details={},
            timestamp=datetime.now(timezone.utc).isoformat(),
            request_id=request_id,
        ).model_dump(),
    )


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
) -> JSONResponse:
    """FastAPI exception handler for standard HTTPException.

    Args:
        request: The incoming request.
        exc: The HTTPException.

    Returns:
        JSONResponse with standardized error format.
    """
    request_id = request.headers.get("x-request-id")
    logger.warning(
        f"HTTPException: {exc.status_code} - {exc.detail} "
        f"(path={request.url.path}, method={request.method})"
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error="http_error",
            error_code=f"http_{exc.status_code}",
            message=str(exc.detail),
            details={},
            timestamp=datetime.now(timezone.utc).isoformat(),
            request_id=request_id,
        ).model_dump(),
    )


def register_error_handlers(app) -> None:
    """Register all error handlers with the FastAPI application.

    Args:
        app: The FastAPI application instance.
    """
    app.add_exception_handler(TwinForgeError, twinforge_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
