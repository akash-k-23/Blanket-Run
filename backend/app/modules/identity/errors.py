from typing import Any


class IdentityError(Exception):
    """Base application error for the Identity & Verification module."""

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


class UnauthorizedError(IdentityError):
    def __init__(
        self,
        message: str = "Authentication required.",
        code: str = "UNAUTHORIZED",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=401, code=code, message=message, details=details)


class ForbiddenError(IdentityError):
    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        code: str = "FORBIDDEN",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=403, code=code, message=message, details=details)


class ShelterNotVerifiedError(ForbiddenError):
    def __init__(self, shelter_id: str, verification_status: str) -> None:
        super().__init__(
            message="Shelter is not verified by an administrator.",
            code="SHELTER_NOT_VERIFIED",
            details={
                "shelter_id": shelter_id,
                "verification_status": verification_status,
            },
        )


class DonorNotVerifiedError(ForbiddenError):
    def __init__(self, donor_id: str, verification_status: str) -> None:
        super().__init__(
            message="Donor is not verified by an administrator.",
            code="DONOR_NOT_VERIFIED",
            details={
                "donor_id": donor_id,
                "verification_status": verification_status,
            },
        )


class NotFoundError(IdentityError):
    def __init__(
        self,
        message: str = "Resource not found.",
        code: str = "NOT_FOUND",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=404, code=code, message=message, details=details)


class ConflictError(IdentityError):
    def __init__(
        self,
        message: str = "Request conflicts with current resource state.",
        code: str = "CONFLICT",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=409, code=code, message=message, details=details)


class DatabaseUnavailableError(IdentityError):
    def __init__(
        self,
        message: str = (
            "Shared database provider (app.core.database.get_db) is not available yet."
        ),
        code: str = "DATABASE_NOT_CONFIGURED",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=503, code=code, message=message, details=details)
