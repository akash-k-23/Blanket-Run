"""Structured errors for Handover, OTP & Honest Ledger (Member 4)."""

from __future__ import annotations

from typing import Any


class CustodyLedgerError(Exception):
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


class MissingIdempotencyKeyError(CustodyLedgerError):
    def __init__(self) -> None:
        super().__init__(
            status_code=400,
            code="MISSING_IDEMPOTENCY_KEY",
            message="Header 'Idempotency-Key' is required for this operation.",
        )


class CustodyValidationError(CustodyLedgerError):
    def __init__(
        self,
        message: str,
        code: str = "VALIDATION_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=422, code=code, message=message, details=details)


class EvidenceTooShortError(CustodyLedgerError):
    def __init__(self, actual_length: int, min_length: int = 20) -> None:
        super().__init__(
            status_code=422,
            code="EVIDENCE_TOO_SHORT",
            message=f"Evidence note must be at least {min_length} characters after trimming.",
            details={"actual_length": actual_length, "min_length": min_length},
        )


class CustodyForbiddenError(CustodyLedgerError):
    def __init__(
        self,
        message: str = "You do not have permission to access this resource.",
        code: str = "FORBIDDEN",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=403, code=code, message=message, details=details)


class CustodyNotFoundError(CustodyLedgerError):
    def __init__(
        self,
        message: str = "Resource not found.",
        code: str = "NOT_FOUND",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=404, code=code, message=message, details=details)


class InvalidStateTransitionError(CustodyLedgerError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            status_code=409,
            code="INVALID_STATE_TRANSITION",
            message=message,
            details=details,
        )


class IdempotencyConflictError(CustodyLedgerError):
    def __init__(self, idempotency_key: str) -> None:
        super().__init__(
            status_code=409,
            code="IDEMPOTENCY_CONFLICT",
            message="This Idempotency-Key was already used with a different request payload.",
            details={"idempotency_key": idempotency_key},
        )


class OtpInvalidError(CustodyLedgerError):
    def __init__(self, attempts_remaining: int) -> None:
        super().__init__(
            status_code=400,
            code="OTP_INVALID",
            message="Invalid OTP code. Please verify with the donor and try again.",
            details={"attempts_remaining": max(0, attempts_remaining)},
        )


class OtpExpiredError(CustodyLedgerError):
    def __init__(self, handover_id: str) -> None:
        super().__init__(
            status_code=410,
            code="OTP_EXPIRED",
            message="This OTP has expired. Ask the donor to generate a fresh OTP.",
            details={"handover_id": handover_id},
        )


class OtpLockedError(CustodyLedgerError):
    def __init__(self, handover_id: str) -> None:
        super().__init__(
            status_code=423,
            code="OTP_LOCKED",
            message=(
                "Maximum OTP verification attempts exceeded. This handover OTP is locked "
                "until an administrator unlocks it."
            ),
            details={"handover_id": handover_id},
        )


class OtpLockedRequiresAdminError(CustodyLedgerError):
    def __init__(self, handover_id: str) -> None:
        super().__init__(
            status_code=409,
            code="OTP_LOCKED_REQUIRES_ADMIN",
            message="The OTP for this handover is locked. An administrator must unlock it first.",
            details={"handover_id": handover_id},
        )


class MaxOtpRegenerationsError(CustodyLedgerError):
    def __init__(self, handover_id: str, max_regenerations: int) -> None:
        super().__init__(
            status_code=409,
            code="MAX_OTP_REGENERATIONS_REACHED",
            message=f"Maximum of {max_regenerations} OTP regenerations reached for this handover.",
            details={"handover_id": handover_id, "max_regenerations": max_regenerations},
        )


class OtpAlreadyIssuedError(CustodyLedgerError):
    def __init__(self, idempotency_key: str) -> None:
        super().__init__(
            status_code=409,
            code="OTP_ALREADY_ISSUED_USE_NEW_KEY",
            message=(
                "An OTP was already issued for this Idempotency-Key. Plaintext OTPs are shown "
                "only once and cannot be re-displayed; use a new Idempotency-Key to regenerate."
            ),
            details={"idempotency_key": idempotency_key},
        )


class OverReceiptRequiresAdminError(CustodyLedgerError):
    def __init__(self, handover_id: str) -> None:
        super().__init__(
            status_code=409,
            code="OVER_RECEIPT_REQUIRES_ADMIN",
            message=(
                "Over-receipt handovers are automatically disputed and require administrator "
                "investigation; donor cannot click Agree."
            ),
            details={"handover_id": handover_id},
        )


class InvalidSplitSumError(CustodyLedgerError):
    def __init__(self, *, actual_sum: int, expected_sum: int) -> None:
        super().__init__(
            status_code=409,
            code="INVALID_SPLIT_SUM",
            message=(
                f"Resolution quantities must sum to exactly {expected_sum} "
                f"(received sum {actual_sum})."
            ),
            details={"actual_sum": actual_sum, "expected_sum": expected_sum},
        )


class NotClaimedByYouError(CustodyLedgerError):
    def __init__(self, investigation_id: str) -> None:
        super().__init__(
            status_code=409,
            code="NOT_CLAIMED_BY_YOU",
            message="Only the administrator who claimed this investigation can resolve it.",
            details={"investigation_id": investigation_id},
        )


class LedgerIntegrityError(CustodyLedgerError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            status_code=500,
            code="LEDGER_INTEGRITY_ERROR",
            message=message,
            details=details,
        )
