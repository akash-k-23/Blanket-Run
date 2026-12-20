"""Shared exception hierarchy expected by Member 3 (`shelters`)."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    def __init__(
        self,
        message: str,
        *,
        error_code: str = "APP_ERROR",
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}

    def to_payload(self, correlation_id: str | None = None) -> dict[str, Any]:
        return {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "details": self.details,
                "correlation_id": correlation_id,
            }
        }


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(message, error_code="NOT_FOUND", status_code=404)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Forbidden.") -> None:
        super().__init__(message, error_code="FORBIDDEN", status_code=403)


class ConflictError(AppError):
    def __init__(self, message: str = "Conflict.") -> None:
        super().__init__(message, error_code="CONFLICT", status_code=409)


class ValidationDomainError(AppError):
    def __init__(self, message: str = "Validation failed.") -> None:
        super().__init__(message, error_code="VALIDATION_ERROR", status_code=422)
