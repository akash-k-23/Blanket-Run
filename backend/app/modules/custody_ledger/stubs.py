"""Cross-module service protocols and standalone stubs for Member 4.

Allows `custody_ledger` to run independently during parallel development and unit tests,
and cleanly accept Member 1, Member 2, and Member 3 real services during integration.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class AuthenticatedActor:
    """Minimal user context matching Member 1's `CurrentUser` attributes."""

    user_id: str
    role: str
    email: str = ""
    profile_id: str | None = None
    verification_status: str | None = None


class InventoryServiceProtocol(Protocol):
    """Contract provided by Member 2 (`app.modules.inventory.service.InventoryService`)."""

    def apply_dispatch_transition(
        self,
        session: Any,
        lot_id: str,
        reserved_qty: int,
        dispatched_qty: int,
    ) -> dict[str, Any]: ...

    def apply_custody_transition(
        self,
        session: Any,
        lot_id: str,
        deltas: dict[str, int],
    ) -> dict[str, Any]: ...


class RequestServiceProtocol(Protocol):
    """Contract provided by Member 3 (`shelter_requests`)."""

    def sync_request_counters(
        self,
        session: Any,
        request_id: str,
        *,
        delta_reserved: int = 0,
        delta_in_transit: int = 0,
        delta_delivered: int = 0,
    ) -> dict[str, Any] | None: ...


class NoOpRequestService:
    """Default stub used until Member 3's RequestService is wired."""

    def sync_request_counters(
        self,
        session: Any,
        request_id: str,
        *,
        delta_reserved: int = 0,
        delta_in_transit: int = 0,
        delta_delivered: int = 0,
    ) -> dict[str, Any] | None:
        return None


class DirectDbInventoryAdapter:
    """Fallback adapter executing atomic lot transitions directly on `inventory_lots`.

    Used only in standalone tests when Member 2's `InventoryService` is not wired.
    Production wiring in `dependencies.py` always prefers Member 2's real `InventoryService`.
    """

    def __init__(self, db: Any) -> None:
        self.db = db

    def apply_dispatch_transition(
        self,
        session: Any,
        lot_id: str,
        reserved_qty: int,
        dispatched_qty: int,
    ) -> dict[str, Any]:
        from app.modules.custody_ledger.constants import (
            INVENTORY_LOTS_COLLECTION,
            utc_now,
        )
        from app.modules.custody_ledger.errors import (
            CustodyNotFoundError,
            InvalidStateTransitionError,
        )

        returned_to_available = reserved_qty - dispatched_qty
        now = utc_now()
        try:
            from pymongo import ReturnDocument

            after = ReturnDocument.AFTER
        except ImportError:
            after = True

        updated = self.db[INVENTORY_LOTS_COLLECTION].find_one_and_update(
            {"_id": lot_id, "reserved_qty": {"$gte": reserved_qty}},
            {
                "$inc": {
                    "reserved_qty": -reserved_qty,
                    "in_transit_qty": dispatched_qty,
                    "available_qty": returned_to_available,
                    "version": 1,
                },
                "$set": {"updated_at": now},
            },
            return_document=after,
            session=session,
        )
        if updated is None:
            existing = self.db[INVENTORY_LOTS_COLLECTION].find_one({"_id": lot_id}, session=session)
            if not existing:
                raise CustodyNotFoundError(
                    message=f"Inventory lot {lot_id} not found.",
                    code="LOT_NOT_FOUND",
                    details={"lot_id": lot_id},
                )
            raise InvalidStateTransitionError(
                message=f"Insufficient reserved stock in lot {lot_id} to dispatch {dispatched_qty}.",
                details={"lot_id": lot_id, "reserved_qty": existing.get("reserved_qty", 0)},
            )
        return {
            "lot_id": lot_id,
            "reserved_qty_released": reserved_qty,
            "dispatched_qty": dispatched_qty,
            "returned_to_available_qty": returned_to_available,
            "lot_snapshot": updated,
        }

    def apply_custody_transition(
        self,
        session: Any,
        lot_id: str,
        deltas: dict[str, int],
    ) -> dict[str, Any]:
        from app.modules.custody_ledger.constants import (
            INVENTORY_LOTS_COLLECTION,
            SHORT_TO_LOT_FIELD,
            utc_now,
        )
        from app.modules.custody_ledger.errors import (
            CustodyNotFoundError,
            InvalidStateTransitionError,
        )

        normalized: dict[str, int] = {}
        for k, v in deltas.items():
            field = SHORT_TO_LOT_FIELD.get(k)
            if not field:
                raise InvalidStateTransitionError(f"Unknown inventory state key: {k}")
            normalized[field] = normalized.get(field, 0) + int(v)

        if sum(normalized.values()) != 0:
            raise InvalidStateTransitionError(
                f"Custody deltas must sum to 0 (got {sum(normalized.values())})."
            )

        filt: dict[str, Any] = {"_id": lot_id}
        for field, delta in normalized.items():
            if delta < 0:
                filt[field] = {"$gte": abs(delta)}

        inc = {**normalized, "version": 1}
        now = utc_now()
        try:
            from pymongo import ReturnDocument

            after = ReturnDocument.AFTER
        except ImportError:
            after = True

        updated = self.db[INVENTORY_LOTS_COLLECTION].find_one_and_update(
            filt,
            {"$inc": inc, "$set": {"updated_at": now}},
            return_document=after,
            session=session,
        )
        if updated is None:
            existing = self.db[INVENTORY_LOTS_COLLECTION].find_one({"_id": lot_id}, session=session)
            if not existing:
                raise CustodyNotFoundError(
                    message=f"Inventory lot {lot_id} not found.",
                    code="LOT_NOT_FOUND",
                    details={"lot_id": lot_id},
                )
            raise InvalidStateTransitionError(
                message=f"Insufficient stock for custody transition on lot {lot_id}.",
                details={"lot_id": lot_id, "deltas": normalized},
            )
        return {"lot_id": lot_id, "deltas": normalized, "lot_snapshot": updated}
