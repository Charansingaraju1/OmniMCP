"""Structured RelayVault exception hierarchy and safe HTTP error responses."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.redaction import redact_value


class RelayVaultError(Exception):
    """Base error with safe client-facing code and HTTP status."""

    status_code: int = 400
    error_code: str = "relayvault_error"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}


class NotFoundError(RelayVaultError):
    status_code = 404
    error_code = "not_found"


class ValidationError(RelayVaultError):
    status_code = 422
    error_code = "validation_error"


class ConflictError(RelayVaultError):
    status_code = 409
    error_code = "conflict"


class AmbiguousAccountError(RelayVaultError):
    status_code = 409
    error_code = "ambiguous_account"


class PermissionDeniedError(RelayVaultError):
    status_code = 403
    error_code = "permission_denied"


class ApprovalRequiredError(RelayVaultError):
    status_code = 403
    error_code = "approval_required"


class AuthExpiredError(RelayVaultError):
    status_code = 401
    error_code = "auth_expired"


class ConnectionDisabledError(RelayVaultError):
    status_code = 403
    error_code = "connection_disabled"


class RateLimitedError(RelayVaultError):
    status_code = 429
    error_code = "rate_limited"


class DownstreamError(RelayVaultError):
    status_code = 502
    error_code = "downstream_error"


class SecurityPolicyError(RelayVaultError):
    status_code = 403
    error_code = "security_policy_violation"


def install_error_handlers(app: FastAPI) -> None:
    """Attach safe exception handlers that never leak stack traces or secrets."""

    @app.exception_handler(RelayVaultError)
    async def handle_relayvault_error(_request: Request, exc: RelayVaultError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_code,
                "message": str(redact_value(exc.message)),
                "details": redact_value(exc.details),
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "message": f"Unexpected server error ({type(exc).__name__}). Check local logs.",
                "details": {},
            },
        )
