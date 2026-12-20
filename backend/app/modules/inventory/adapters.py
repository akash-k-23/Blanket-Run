"""Concrete cross-module adapter implementing Member 3's `ReservationCheckPort`.

Member 3 (`backend/app/modules/shelters/service.py` on branch `pradesh`) defines:

    class ReservationCheckPort(Protocol):
        def has_active_reservation(self, requirement_id: str) -> bool: ...

This adapter satisfies that structural protocol WITHOUT importing `app.modules.shelters`,
avoiding circular imports while delegating directly to the real `InventoryService`.
"""

from __future__ import annotations

from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.powertools import logger
from app.modules.inventory.errors import InventoryValidationError
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.service import InventoryService


class ReservationCheckAdapter:
    """Concrete Member 2 adapter for Member 3's `ReservationCheckPort`."""

    def __init__(self, inventory_service: InventoryService) -> None:
        self._inventory_service = inventory_service

    def has_active_reservation(self, requirement_id: str) -> bool:
        """Return True iff an ACTIVE reservation references `requirement_id`.

        Semantics (matched to `origin/pradesh` `ShelterRequirementService.close_requirement`):
        - Validates `requirement_id` is a non-empty string; raises `InventoryValidationError`
          for invalid inputs so callers fail closed rather than closing wrongly.
        - Queries Member 2's real `reservations` collection via `InventoryService` where
          `shelter_request_id == requirement_id` and `status == "ACTIVE"`.
        - Missing/unreferenced requirement IDs safely return `False`.
        - Storage/PyMongo errors are logged (error type only — no secrets/URIs) and
          re-raised so Member 3's service fails closed with HTTP 503
          (`RESERVATION_SERVICE_UNAVAILABLE`).
        """
        if not isinstance(requirement_id, str) or not requirement_id.strip():
            raise InventoryValidationError(
                message="requirement_id must be a non-empty string.",
                code="INVALID_REQUIREMENT_ID",
            )
        normalized_id = requirement_id.strip()

        try:
            result = self._inventory_service.has_active_reservation(normalized_id)
        except PyMongoError as exc:
            logger.error(
                "Reservation conflict check failed in ReservationCheckAdapter",
                extra={
                    "requirement_id": normalized_id,
                    "error_type": type(exc).__name__,
                },
            )
            raise

        return bool(result)


def build_reservation_check_adapter(db: Database) -> ReservationCheckAdapter:
    """Construct a real `ReservationCheckAdapter` backed by MongoDB `reservations`."""
    repo = InventoryRepository(db)
    service = InventoryService(repo=repo)
    return ReservationCheckAdapter(inventory_service=service)
