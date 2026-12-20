"""Structured error types for the Donation & Inventory module (Member 2)."""

from __future__ import annotations

from typing import Any


class InventoryError(Exception):
    """Base error matching the standard Blanket Run error envelope."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}

    def to_payload(self, correlation_id: str | None = None) -> dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
                "correlation_id": correlation_id,
            }
        }


class InventoryValidationError(InventoryError):
    def __init__(
        self,
        message: str,
        code: str = "VALIDATION_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=422, code=code, message=message, details=details)


class MissingIdempotencyKeyError(InventoryError):
    def __init__(self) -> None:
        super().__init__(
            status_code=400,
            code="MISSING_IDEMPOTENCY_KEY",
            message="Header 'Idempotency-Key' is required for this operation.",
        )


class InventoryForbiddenError(InventoryError):
    def __init__(
        self,
        message: str = "You do not have permission to access this inventory resource.",
        code: str = "FORBIDDEN",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=403, code=code, message=message, details=details)


class InventoryNotFoundError(InventoryError):
    def __init__(
        self,
        message: str = "Resource not found.",
        code: str = "NOT_FOUND",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=404, code=code, message=message, details=details)


class InsufficientStockError(InventoryError):
    def __init__(
        self,
        *,
        lot_id: str,
        available_qty: int,
        requested_qty: int,
        field_name: str = "available_qty",
    ) -> None:
        super().__init__(
            status_code=409,
            code="INSUFFICIENT_STOCK",
            message=f"Insufficient stock in lot {lot_id}: need {requested_qty}, have {available_qty}.",
            details={
                "lot_id": lot_id,
                "field": field_name,
                "available_qty": available_qty,
                "requested_qty": requested_qty,
            },
        )


class IdempotencyConflictError(InventoryError):
    def __init__(self, idempotency_key: str) -> None:
        super().__init__(
            status_code=409,
            code="IDEMPOTENCY_CONFLICT",
            message="This Idempotency-Key was already used with a different request payload.",
            details={"idempotency_key": idempotency_key},
        )


class InvalidStateTransitionError(InventoryError):
    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            status_code=409,
            code="INVALID_STATE_TRANSITION",
            message=message,
            details=details,
        )


class ActiveStockExistsError(InventoryError):
    def __init__(self, collection_point_id: str) -> None:
        super().__init__(
            status_code=409,
            code="ACTIVE_STOCK_EXISTS",
            message=(
                "Cannot deactivate collection point while linked lots have "
                "reserved or in-transit stock."
            ),
            details={"collection_point_id": collection_point_id},
        )


class BalanceInvariantViolationError(InventoryError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            status_code=409,
            code="BALANCE_INVARIANT_VIOLATION",
            message=message,
            details=details,
        )
