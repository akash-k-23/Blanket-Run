"""FastAPI dependencies for Member 4 (Handover, OTP & Honest Ledger).

Uses lazy imports so this module integrates cleanly with M1 (`identity`) and M2 (`inventory`)
without circular dependencies, while remaining cleanly overridable in standalone tests.
"""

from __future__ import annotations

import os
from typing import Any

from fastapi import Depends, Header

from app.modules.custody_ledger.constants import (
    OTP_MAX_ATTEMPTS,
    OTP_MAX_REGENERATIONS,
    OTP_TTL_MINUTES,
    SLA_OVERDUE_HOURS,
    utc_now,
)
from app.modules.custody_ledger.errors import MissingIdempotencyKeyError
from app.modules.custody_ledger.repository import CustodyRepository, LedgerRepository
from app.modules.custody_ledger.service import CustodyService, LedgerService
from app.modules.custody_ledger.stubs import (
    AuthenticatedActor,
    DirectDbInventoryAdapter,
    InventoryServiceProtocol,
    NoOpRequestService,
    RequestServiceProtocol,
)


def get_clock():
    """Injectable UTC clock provider (overridden in tests for OTP expiry / 24h SLA)."""
    return utc_now


def get_otp_pepper() -> str:
    """Server-side pepper for HMAC-SHA256 OTP hashing.

    Checks environment variables first, then falls back to Pydantic `Settings`
    (which reads `backend/.env` without exporting keys into `os.environ`).
    """
    pepper = os.getenv("OTP_SECRET_KEY", "").strip()
    if not pepper:
        pepper = os.getenv("JWT_SECRET_KEY", "").strip()
    if not pepper:
        try:
            from app.core.config import get_settings

            settings = get_settings()
            if settings.otp_secret_key is not None:
                pepper = settings.otp_secret_key.get_secret_value().strip()
            if not pepper:
                pepper = settings.jwt_secret_key.get_secret_value().strip()
        except Exception:
            pepper = ""
    if not pepper:
        raise RuntimeError(
            "OTP_SECRET_KEY (or JWT_SECRET_KEY fallback) must be configured in the environment or backend/.env."
        )
    return pepper


def get_database() -> Any:
    """Delegate directly to Member 2's shared database provider `app.core.database.get_db`."""
    from app.core.database import get_db

    return get_db()


def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Any = Depends(get_database),
) -> AuthenticatedActor:
    """Delegate Bearer JWT authentication to Member 1's `IdentityService`."""
    from app.modules.identity.errors import UnauthorizedError
    from app.modules.identity.repository import IdentityRepository
    from app.modules.identity.service import IdentityService

    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError(
            message="Missing or invalid Authorization Bearer header.",
            code="UNAUTHORIZED",
        )
    token = authorization[7:].strip()
    if not token:
        raise UnauthorizedError(
            message="Missing or invalid Authorization Bearer header.",
            code="UNAUTHORIZED",
        )
    user = IdentityService(IdentityRepository(db)).authenticate_token(token)
    return AuthenticatedActor(
        user_id=user.user_id,
        role=user.role,
        email=getattr(user, "email", ""),
        profile_id=getattr(user, "profile_id", None),
        verification_status=getattr(user, "verification_status", None),
    )


def get_ledger_service(
    db: Any = Depends(get_database),
    clock=Depends(get_clock),
) -> LedgerService:
    return LedgerService(LedgerRepository(db), clock=clock)


def get_request_service() -> RequestServiceProtocol:
    """Override hook for Member 3's RequestService (`sync_request_counters`)."""
    return NoOpRequestService()


def get_inventory_service(db: Any = Depends(get_database)) -> InventoryServiceProtocol:
    """Prefer Member 2's real `InventoryService`; fall back to atomic DB adapter standalone."""
    try:
        from app.modules.identity.repository import IdentityRepository
        from app.modules.identity.service import IdentityService
        from app.modules.inventory.repository import InventoryRepository
        from app.modules.inventory.service import InventoryService

        return InventoryService(
            repo=InventoryRepository(db),
            identity_service=IdentityService(IdentityRepository(db)),
            request_service=NoOpRequestService(),
            ledger_service=LedgerService(LedgerRepository(db)),
        )
    except ImportError:
        return DirectDbInventoryAdapter(db)


def get_custody_service(
    db: Any = Depends(get_database),
    ledger_service: LedgerService = Depends(get_ledger_service),
    inventory_service: InventoryServiceProtocol = Depends(get_inventory_service),
    request_service: RequestServiceProtocol = Depends(get_request_service),
    otp_pepper: str = Depends(get_otp_pepper),
    clock=Depends(get_clock),
) -> CustodyService:
    return CustodyService(
        repo=CustodyRepository(db),
        ledger_service=ledger_service,
        inventory_service=inventory_service,
        request_service=request_service,
        otp_pepper=otp_pepper,
        otp_ttl_minutes=int(os.getenv("OTP_TTL_MINUTES", str(OTP_TTL_MINUTES))),
        otp_max_attempts=int(os.getenv("OTP_MAX_ATTEMPTS", str(OTP_MAX_ATTEMPTS))),
        otp_max_regenerations=int(os.getenv("OTP_MAX_REGENERATIONS", str(OTP_MAX_REGENERATIONS))),
        sla_hours=int(os.getenv("SLA_OVERDUE_HOURS", str(SLA_OVERDUE_HOURS))),
        clock=clock,
    )


def require_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str:
    if idempotency_key is None or not idempotency_key.strip():
        raise MissingIdempotencyKeyError()
    return idempotency_key.strip()
