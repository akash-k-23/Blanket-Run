"""Cross-module service contract protocols, stubs, and canonical request hashing.

Member 3 (RequestService) and Member 4 (LedgerService) plug their real implementations
into `InventoryService` via these protocols without modifying inventory business logic.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Protocol


def compute_request_hash(payload: dict[str, Any]) -> str:
    """Deterministic SHA-256 fingerprint for idempotency conflict detection."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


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


class LedgerServiceProtocol(Protocol):
    """Contract provided by Member 4 (`custody_ledger`)."""

    def append_event(
        self,
        session: Any,
        *,
        event_type: str,
        actor_user_id: str,
        actor_role: str,
        lot_id: str | None = None,
        shelter_id: str | None = None,
        donor_id: str | None = None,
        reservation_id: str | None = None,
        handover_id: str | None = None,
        investigation_id: str | None = None,
        qty_deltas: dict[str, int] | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]: ...


class NoOpRequestService:
    """Default stub used until Member 3's RequestService is integrated."""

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


@dataclass
class RecordingLedgerService:
    """Lightweight in-memory ledger stub used until Member 4's LedgerService is integrated.

    Never writes fake rows into MongoDB `ledger_entries` so Member 4's real hash chain
    always starts cleanly at genesis `entry_number = 1`.
    """

    events: list[dict[str, Any]] = field(default_factory=list)
    _seq: int = 0

    def append_event(
        self,
        session: Any,
        *,
        event_type: str,
        actor_user_id: str,
        actor_role: str,
        lot_id: str | None = None,
        shelter_id: str | None = None,
        donor_id: str | None = None,
        reservation_id: str | None = None,
        handover_id: str | None = None,
        investigation_id: str | None = None,
        qty_deltas: dict[str, int] | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        self._seq += 1
        entry = {
            "entry_number": self._seq,
            "event_type": event_type,
            "actor_user_id": actor_user_id,
            "actor_role": actor_role,
            "lot_id": lot_id,
            "shelter_id": shelter_id,
            "donor_id": donor_id,
            "reservation_id": reservation_id,
            "handover_id": handover_id,
            "investigation_id": investigation_id,
            "qty_deltas": qty_deltas or {},
            "metadata": metadata or {},
            "correlation_id": correlation_id,
        }
        self.events.append(entry)
        return entry


class NoOpLedgerService:
    """Production-safe stub while Member 4's Honest Ledger is not yet wired."""

    def append_event(
        self,
        session: Any,
        *,
        event_type: str,
        actor_user_id: str,
        actor_role: str,
        lot_id: str | None = None,
        shelter_id: str | None = None,
        donor_id: str | None = None,
        reservation_id: str | None = None,
        handover_id: str | None = None,
        investigation_id: str | None = None,
        qty_deltas: dict[str, int] | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        return {"entry_number": None, "event_type": event_type, "stub": True}


class StubInventoryService:
    """Fake implementing Member 2's cross-module hooks for Member 4's parallel tests."""

    def __init__(self) -> None:
        self.dispatch_calls: list[dict[str, Any]] = []
        self.custody_calls: list[dict[str, Any]] = []

    def apply_dispatch_transition(
        self,
        session: Any,
        lot_id: str,
        reserved_qty: int,
        dispatched_qty: int,
    ) -> dict[str, Any]:
        undispatched = reserved_qty - dispatched_qty
        call = {
            "lot_id": lot_id,
            "reserved_qty_released": reserved_qty,
            "dispatched_qty": dispatched_qty,
            "returned_to_available_qty": undispatched,
        }
        self.dispatch_calls.append(call)
        return call

    def apply_custody_transition(
        self,
        session: Any,
        lot_id: str,
        deltas: dict[str, int],
    ) -> dict[str, Any]:
        call = {"lot_id": lot_id, "deltas": deltas}
        self.custody_calls.append(call)
        return call
