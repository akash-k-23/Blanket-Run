"""FastAPI dependencies for Member 2 (Donation & Inventory)."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Header

from app.modules.identity.dependencies import get_database, get_identity_service
from app.modules.identity.service import IdentityService
from app.modules.inventory.adapters import ReservationCheckAdapter
from app.modules.inventory.errors import MissingIdempotencyKeyError
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.service import InventoryService
from app.modules.inventory.stubs import (
    LedgerServiceProtocol,
    NoOpLedgerService,
    NoOpRequestService,
    RequestServiceProtocol,
)


def get_request_service() -> RequestServiceProtocol:
    """Override hook for Member 3's RequestService integration."""
    return NoOpRequestService()


def get_ledger_service(db: Any = Depends(get_database)) -> LedgerServiceProtocol:
    """Wire Member 4's real append-only hash-chained `LedgerService`."""
    from app.modules.custody_ledger.repository import LedgerRepository
    from app.modules.custody_ledger.service import LedgerService

    return LedgerService(LedgerRepository(db))


def get_inventory_service(
    db: Any = Depends(get_database),
    identity_service: IdentityService = Depends(get_identity_service),
    request_service: RequestServiceProtocol = Depends(get_request_service),
    ledger_service: LedgerServiceProtocol = Depends(get_ledger_service),
) -> InventoryService:
    return InventoryService(
        repo=InventoryRepository(db),
        identity_service=identity_service,
        request_service=request_service,
        ledger_service=ledger_service,
    )


def require_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str:
    if idempotency_key is None or not idempotency_key.strip():
        raise MissingIdempotencyKeyError()
    return idempotency_key.strip()


def get_reservation_check_port(
    service: InventoryService = Depends(get_inventory_service),
) -> ReservationCheckAdapter:
    """Provide the concrete Member 2 adapter for Member 3's `ReservationCheckPort`."""
    return ReservationCheckAdapter(inventory_service=service)
