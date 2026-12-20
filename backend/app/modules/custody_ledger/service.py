"""Domain services for Handover, OTP, Investigations, Honest Ledger, SLA & Admin Overview."""

from __future__ import annotations

import logging
import random
import time
from datetime import timedelta
from typing import Any

from app.modules.custody_ledger.constants import (
    ActorRole,
    DisputeReason,
    DonorDecision,
    HANDOVER_ID_PREFIX,
    HASH_VERSION,
    HandoverStatus,
    INVESTIGATION_ID_PREFIX,
    InvestigationReason,
    InvestigationStatus,
    LEDGER_ID_PREFIX,
    LedgerEventType,
    MIN_EVIDENCE_LENGTH,
    OTP_ID_PREFIX,
    OTP_MAX_ATTEMPTS,
    OTP_MAX_REGENERATIONS,
    OTP_TTL_MINUTES,
    OtpStatus,
    SLA_OVERDUE_HOURS,
    SourceInventoryState,
    compute_request_hash,
    ensure_utc,
    new_id,
    utc_iso_z,
    utc_now,
)
from app.modules.custody_ledger.errors import (
    CustodyForbiddenError,
    CustodyNotFoundError,
    CustodyValidationError,
    EvidenceTooShortError,
    IdempotencyConflictError,
    InvalidSplitSumError,
    InvalidStateTransitionError,
    LedgerIntegrityError,
    MaxOtpRegenerationsError,
    NotClaimedByYouError,
    OtpAlreadyIssuedError,
    OtpExpiredError,
    OtpInvalidError,
    OtpLockedError,
    OtpLockedRequiresAdminError,
    OverReceiptRequiresAdminError,
)
from app.modules.custody_ledger.ledger import (
    compute_entry_hash,
    normalize_qty_deltas,
    sanitize_ledger_metadata,
    verify_hash_chain,
)
from app.modules.custody_ledger.otp import (
    generate_otp,
    generate_salt_hex,
    hash_otp,
    mask_otp_record,
    verify_otp,
)
from app.modules.custody_ledger.reconciliation import run_reconciliation
from app.modules.custody_ledger.repository import CustodyRepository, LedgerRepository
from app.modules.custody_ledger.stubs import (
    AuthenticatedActor,
    InventoryServiceProtocol,
    NoOpRequestService,
    RequestServiceProtocol,
)

logger = logging.getLogger("blanket-run-custody-ledger")

try:
    from pymongo.errors import DuplicateKeyError, OperationFailure
except ImportError:  # pragma: no cover

    class DuplicateKeyError(Exception):
        pass

    class OperationFailure(Exception):
        code = None


def _is_retryable_ledger_error(exc: Exception) -> bool:
    if isinstance(exc, DuplicateKeyError):
        return True
    if exc.__class__.__name__ == "DuplicateKeyError":
        return True
    if isinstance(exc, OperationFailure) and getattr(exc, "code", None) == 112:
        return True
    return "duplicate" in str(exc).lower() and ("entry_number" in str(exc) or "prev_hash" in str(exc))


def _serialize_handover(
    doc: dict[str, Any],
    *,
    active_otp: dict[str, Any] | None = None,
    ledger_entry_numbers: list[int] | None = None,
) -> dict[str, Any]:
    reserved_qty = int(doc.get("reserved_qty_snapshot", 0))
    dispatched_qty = int(doc.get("dispatched_qty", 0))
    return {
        "handover_id": doc["_id"],
        "reservation_id": doc["reservation_id"],
        "lot_id": doc["lot_id"],
        "donor_id": doc["donor_id"],
        "shelter_id": doc["shelter_id"],
        "shelter_request_id": doc.get("shelter_request_id"),
        "item_type": doc["item_type"],
        "reserved_qty_snapshot": reserved_qty,
        "dispatched_qty": dispatched_qty,
        "released_to_available_qty": max(0, reserved_qty - dispatched_qty),
        "shelter_received_qty": doc.get("shelter_received_qty"),
        "shelter_count_note": doc.get("shelter_count_note"),
        "shelter_counted_at": doc.get("shelter_counted_at"),
        "shelter_counted_by": doc.get("shelter_counted_by"),
        "donor_decision": doc.get("donor_decision"),
        "donor_ack_note": doc.get("donor_ack_note"),
        "donor_acked_at": doc.get("donor_acked_at"),
        "donor_acked_by": doc.get("donor_acked_by"),
        "confirmed_delivered_qty": int(doc.get("confirmed_delivered_qty", 0)),
        "unaccounted_qty": int(doc.get("unaccounted_qty", 0)),
        "dispute_reason": doc.get("dispute_reason"),
        "investigation_id": doc.get("investigation_id"),
        "status": doc["status"],
        "otp_regeneration_count": int(doc.get("otp_regeneration_count", 0)),
        "active_otp": mask_otp_record(active_otp),
        "sla_shelter_due_at": doc.get("sla_shelter_due_at"),
        "sla_shelter_overdue_notified_at": doc.get("sla_shelter_overdue_notified_at"),
        "sla_donor_due_at": doc.get("sla_donor_due_at"),
        "sla_donor_overdue_notified_at": doc.get("sla_donor_overdue_notified_at"),
        "dispatched_at": doc.get("dispatched_at"),
        "completed_at": doc.get("completed_at"),
        "version": int(doc.get("version", 1)),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
        "ledger_entry_numbers": ledger_entry_numbers if ledger_entry_numbers is not None else [],
    }


def _serialize_ledger_entry(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "entry_id": doc["_id"],
        "entry_number": int(doc["entry_number"]),
        "prev_hash": doc["prev_hash"],
        "entry_hash": doc["entry_hash"],
        "hash_version": doc.get("hash_version", HASH_VERSION),
        "event_type": doc["event_type"],
        "actor_user_id": doc["actor_user_id"],
        "actor_role": doc["actor_role"],
        "lot_id": doc.get("lot_id"),
        "shelter_id": doc.get("shelter_id"),
        "donor_id": doc.get("donor_id"),
        "reservation_id": doc.get("reservation_id"),
        "handover_id": doc.get("handover_id"),
        "investigation_id": doc.get("investigation_id"),
        "qty_deltas": doc.get("qty_deltas") or {},
        "metadata": doc.get("metadata") or {},
        "correlation_id": doc.get("correlation_id"),
        "occurred_at": doc["occurred_at"],
        "created_at": doc.get("created_at"),
    }


def _serialize_investigation(doc: dict[str, Any]) -> dict[str, Any]:
    dispatched = int(doc.get("dispatched_qty", 0))
    received = int(doc.get("shelter_received_qty", 0))
    source_state = doc.get("source_inventory_state")
    qty_under_inv = (
        max(0, dispatched - received)
        if source_state == SourceInventoryState.UNACCOUNTED.value
        else dispatched
    )
    return {
        "investigation_id": doc["_id"],
        "handover_id": doc["handover_id"],
        "lot_id": doc["lot_id"],
        "donor_id": doc["donor_id"],
        "shelter_id": doc["shelter_id"],
        "reason": doc["reason"],
        "source_inventory_state": source_state,
        "dispatched_qty": dispatched,
        "shelter_received_qty": received,
        "discrepancy_qty": int(doc.get("discrepancy_qty", 0)),
        "qty_under_investigation": qty_under_inv,
        "status": doc["status"],
        "assigned_admin_id": doc.get("assigned_admin_id"),
        "claimed_at": doc.get("claimed_at"),
        "resolution": doc.get("resolution"),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }


class LedgerService:
    """Append-only, SHA-256 hash-chained Honest Ledger service.

    Implements Member 2's `LedgerServiceProtocol` exactly so it can be plugged into
    `app.modules.inventory.dependencies.get_ledger_service` without changing M2 code.
    """

    def __init__(self, repo: LedgerRepository, *, clock=utc_now) -> None:
        self.repo = repo
        self.clock = clock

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
        """Append a single tamper-evident hash-chained event with concurrency retries."""
        safe_metadata = sanitize_ledger_metadata(metadata)
        normalized_deltas = normalize_qty_deltas(qty_deltas)

        max_retries = 10
        last_exc: Exception | None = None

        for attempt in range(max_retries):
            now = self.clock()
            occurred_at = utc_iso_z(now)
            next_seq, prev_hash = self.repo.reserve_next_sequence(now, session=session)
            entry = {
                "_id": new_id(LEDGER_ID_PREFIX),
                "entry_number": next_seq,
                "prev_hash": prev_hash,
                "hash_version": HASH_VERSION,
                "event_type": str(event_type),
                "actor_user_id": str(actor_user_id),
                "actor_role": str(actor_role),
                "lot_id": lot_id,
                "shelter_id": shelter_id,
                "donor_id": donor_id,
                "reservation_id": reservation_id,
                "handover_id": handover_id,
                "investigation_id": investigation_id,
                "qty_deltas": normalized_deltas,
                "metadata": safe_metadata,
                "correlation_id": correlation_id or f"corr-{new_id('req')}",
                "occurred_at": occurred_at,
                "created_at": now,
            }
            entry["entry_hash"] = compute_entry_hash(entry)
            try:
                self.repo.insert_entry(entry, session=session)
                self.repo.update_sequence_last_hash(
                    entry_number=next_seq,
                    entry_hash=entry["entry_hash"],
                    now=now,
                    session=session,
                )
                return _serialize_ledger_entry(entry)
            except Exception as exc:
                if _is_retryable_ledger_error(exc) and attempt < max_retries - 1:
                    last_exc = exc
                    time.sleep(0.002 + random.uniform(0, 0.008))
                    continue
                raise

        raise LedgerIntegrityError(
            "Unable to append ledger entry after concurrent write retries.",
            details={"reason": str(last_exc)},
        )

    def list_entries(
        self,
        actor: AuthenticatedActor,
        *,
        lot_id: str | None = None,
        handover_id: str | None = None,
        shelter_id: str | None = None,
        event_type: str | None = None,
        from_entry: int | None = None,
        to_entry: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {}
        if actor.role == ActorRole.DONOR.value:
            query["donor_id"] = actor.profile_id or "__none__"
        elif actor.role == ActorRole.SHELTER.value:
            query["shelter_id"] = actor.profile_id or "__none__"
        elif actor.role != ActorRole.ADMIN.value:
            raise CustodyForbiddenError()

        if lot_id:
            query["lot_id"] = lot_id
        if handover_id:
            query["handover_id"] = handover_id
        if shelter_id:
            if actor.role == ActorRole.SHELTER.value and shelter_id != actor.profile_id:
                raise CustodyForbiddenError("You may only view ledger entries for your shelter.")
            query["shelter_id"] = shelter_id
        if event_type:
            query["event_type"] = event_type
        if from_entry is not None or to_entry is not None:
            num_range: dict[str, int] = {}
            if from_entry is not None:
                num_range["$gte"] = int(from_entry)
            if to_entry is not None:
                num_range["$lte"] = int(to_entry)
            query["entry_number"] = num_range

        docs, total = self.repo.find_entries(query, page=page, page_size=page_size)
        return {
            "items": [_serialize_ledger_entry(d) for d in docs],
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_next": page * page_size < total,
        }

    def get_entry_by_number(
        self, actor: AuthenticatedActor, entry_number: int
    ) -> dict[str, Any]:
        doc = self.repo.get_by_entry_number(entry_number)
        if doc is None:
            raise CustodyNotFoundError(
                message=f"Ledger entry #{entry_number} not found.",
                code="LEDGER_ENTRY_NOT_FOUND",
            )
        if actor.role == ActorRole.DONOR.value and doc.get("donor_id") != actor.profile_id:
            raise CustodyForbiddenError()
        if actor.role == ActorRole.SHELTER.value and doc.get("shelter_id") != actor.profile_id:
            raise CustodyForbiddenError()
        return _serialize_ledger_entry(doc)

    def verify_chain(self) -> dict[str, Any]:
        entries = self.repo.list_all_entries_ordered()
        return verify_hash_chain(entries)


class CustodyService:
    """Two-party custody workflow: dispatch, CSPRNG OTP, shelter count, donor ack, investigations."""

    def __init__(
        self,
        *,
        repo: CustodyRepository,
        ledger_service: LedgerService,
        inventory_service: InventoryServiceProtocol,
        request_service: RequestServiceProtocol | None = None,
        otp_pepper: str,
        otp_ttl_minutes: int = OTP_TTL_MINUTES,
        otp_max_attempts: int = OTP_MAX_ATTEMPTS,
        otp_max_regenerations: int = OTP_MAX_REGENERATIONS,
        sla_hours: int = SLA_OVERDUE_HOURS,
        clock=utc_now,
    ) -> None:
        self.repo = repo
        self.ledger_service = ledger_service
        self.inventory_service = inventory_service
        self.request_service = request_service or NoOpRequestService()
        self.otp_pepper = otp_pepper
        self.otp_ttl_minutes = otp_ttl_minutes
        self.otp_max_attempts = otp_max_attempts
        self.otp_max_regenerations = otp_max_regenerations
        self.sla_hours = sla_hours
        self.clock = clock

    # ------------------------------------------------------------------
    # Authorization helpers
    # ------------------------------------------------------------------

    def _assert_donor_owns(self, actor: AuthenticatedActor, donor_id: str) -> None:
        if actor.role != ActorRole.DONOR.value or not actor.profile_id:
            raise CustodyForbiddenError("Only the owning donor can perform this action.")
        if actor.profile_id != donor_id:
            raise CustodyForbiddenError("You do not own this handover or reservation.")

    def _assert_shelter_owns(self, actor: AuthenticatedActor, shelter_id: str) -> None:
        if actor.role != ActorRole.SHELTER.value or not actor.profile_id:
            raise CustodyForbiddenError("Only the receiving shelter can perform this action.")
        if actor.profile_id != shelter_id:
            raise CustodyForbiddenError("This handover does not belong to your shelter.")

    def _assert_can_view_handover(self, actor: AuthenticatedActor, doc: dict[str, Any]) -> None:
        if actor.role == ActorRole.ADMIN.value:
            return
        if actor.role == ActorRole.DONOR.value and doc.get("donor_id") == actor.profile_id:
            return
        if actor.role == ActorRole.SHELTER.value and doc.get("shelter_id") == actor.profile_id:
            return
        raise CustodyForbiddenError("You do not have permission to view this handover.")

    # ------------------------------------------------------------------
    # 1. Dispatch (full or partial)
    # ------------------------------------------------------------------

    def dispatch_reservation(
        self,
        actor: AuthenticatedActor,
        *,
        reservation_id: str,
        dispatched_qty: int,
        idempotency_key: str,
        correlation_id: str | None = None,
        session: Any = None,
    ) -> dict[str, Any]:
        if actor.role != ActorRole.DONOR.value or not actor.profile_id:
            raise CustodyForbiddenError("Only donors can dispatch reservations.")

        req_hash = compute_request_hash(
            {"reservation_id": reservation_id, "dispatched_qty": dispatched_qty}
        )

        # Idempotent replay check
        existing_by_key = self.repo.get_handover_by_dispatch_key(idempotency_key, session=session)
        if existing_by_key is not None:
            if existing_by_key.get("donor_id") != actor.profile_id:
                raise CustodyForbiddenError()
            if existing_by_key.get("dispatch_request_hash") != req_hash:
                raise IdempotencyConflictError(idempotency_key)
            return _serialize_handover(
                existing_by_key,
                active_otp=self.repo.get_active_otp(existing_by_key["_id"], session=session),
            )

        reservation = self.repo.get_reservation(reservation_id, session=session)
        if reservation is None:
            raise CustodyNotFoundError(
                message=f"Reservation {reservation_id} not found.",
                code="RESERVATION_NOT_FOUND",
                details={"reservation_id": reservation_id},
            )
        self._assert_donor_owns(actor, reservation["donor_id"])

        if reservation.get("status") != "ACTIVE":
            raise InvalidStateTransitionError(
                message=(
                    f"Reservation {reservation_id} cannot be dispatched because its status is "
                    f"'{reservation.get('status')}'."
                ),
                details={"reservation_id": reservation_id, "status": reservation.get("status")},
            )

        reserved_qty = int(reservation["reserved_qty"])
        if dispatched_qty < 1 or dispatched_qty > reserved_qty:
            raise CustodyValidationError(
                message=(
                    f"dispatched_qty must be between 1 and reserved_qty ({reserved_qty})."
                ),
                details={"reserved_qty": reserved_qty, "dispatched_qty": dispatched_qty},
            )

        # Check no duplicate handover for reservation
        if self.repo.get_handover_by_reservation(reservation_id, session=session) is not None:
            raise InvalidStateTransitionError(
                message=f"Reservation {reservation_id} already has a handover record."
            )

        now = self.clock()
        released_qty = reserved_qty - dispatched_qty

        # Atomic reservation status flip ACTIVE -> DISPATCHED
        updated_res = self.repo.atomic_mark_reservation_dispatched(
            reservation_id,
            dispatched_qty=dispatched_qty,
            released_qty=released_qty,
            now=now,
            session=session,
        )
        if updated_res is None:
            raise InvalidStateTransitionError(
                message=f"Reservation {reservation_id} was already dispatched or cancelled."
            )

        # Move inventory atomically via M2 service contract
        self.inventory_service.apply_dispatch_transition(
            session,
            reservation["lot_id"],
            reserved_qty,
            dispatched_qty,
        )

        # Sync M3 shelter_request mirror counters if linked
        shelter_request_id = reservation.get("shelter_request_id")
        if shelter_request_id:
            self.request_service.sync_request_counters(
                session,
                shelter_request_id,
                delta_reserved=-reserved_qty,
                delta_in_transit=dispatched_qty,
                delta_delivered=0,
            )

        handover_id = new_id(HANDOVER_ID_PREFIX)
        handover_doc = {
            "_id": handover_id,
            "reservation_id": reservation_id,
            "lot_id": reservation["lot_id"],
            "donor_id": reservation["donor_id"],
            "shelter_id": reservation["shelter_id"],
            "shelter_request_id": shelter_request_id,
            "item_type": reservation["item_type"],
            "reserved_qty_snapshot": reserved_qty,
            "dispatched_qty": dispatched_qty,
            "shelter_received_qty": None,
            "shelter_count_note": None,
            "shelter_counted_at": None,
            "shelter_counted_by": None,
            "donor_decision": None,
            "donor_ack_note": None,
            "donor_acked_at": None,
            "donor_acked_by": None,
            "confirmed_delivered_qty": 0,
            "unaccounted_qty": 0,
            "dispute_reason": None,
            "investigation_id": None,
            "status": HandoverStatus.IN_TRANSIT.value,
            "otp_regeneration_count": 0,
            "sla_shelter_due_at": now + timedelta(hours=self.sla_hours),
            "sla_shelter_overdue_notified_at": None,
            "sla_donor_due_at": None,
            "sla_donor_overdue_notified_at": None,
            "dispatch_idempotency_key": idempotency_key,
            "dispatch_request_hash": req_hash,
            "shelter_count_idempotency_key": None,
            "ack_idempotency_key": None,
            "dispatched_at": now,
            "completed_at": None,
            "version": 1,
            "created_at": now,
            "updated_at": now,
        }
        self.repo.insert_handover(handover_doc, session=session)

        entry_numbers: list[int] = []
        disp_entry = self.ledger_service.append_event(
            session,
            event_type=LedgerEventType.STOCK_DISPATCHED.value,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            lot_id=reservation["lot_id"],
            shelter_id=reservation["shelter_id"],
            donor_id=reservation["donor_id"],
            reservation_id=reservation_id,
            handover_id=handover_id,
            qty_deltas={"reserved": -dispatched_qty, "in_transit": dispatched_qty},
            metadata={
                "dispatched_qty": dispatched_qty,
                "reserved_qty_snapshot": reserved_qty,
            },
            correlation_id=correlation_id,
        )
        entry_numbers.append(int(disp_entry["entry_number"]))

        if released_qty > 0:
            rel_entry = self.ledger_service.append_event(
                session,
                event_type=LedgerEventType.PARTIAL_DISPATCH_RELEASE.value,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                lot_id=reservation["lot_id"],
                shelter_id=reservation["shelter_id"],
                donor_id=reservation["donor_id"],
                reservation_id=reservation_id,
                handover_id=handover_id,
                qty_deltas={"reserved": -released_qty, "available": released_qty},
                metadata={"released_qty": released_qty, "reason": "PARTIAL_DISPATCH"},
                correlation_id=correlation_id,
            )
            entry_numbers.append(int(rel_entry["entry_number"]))

        return _serialize_handover(handover_doc, ledger_entry_numbers=entry_numbers)

    def list_handovers(
        self,
        actor: AuthenticatedActor,
        *,
        status: str | None = None,
        overdue: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {}
        if actor.role == ActorRole.DONOR.value:
            query["donor_id"] = actor.profile_id or "__none__"
        elif actor.role == ActorRole.SHELTER.value:
            query["shelter_id"] = actor.profile_id or "__none__"
        elif actor.role != ActorRole.ADMIN.value:
            raise CustodyForbiddenError()

        if status:
            query["status"] = status

        docs, total = self.repo.list_handovers(query, page=page, page_size=page_size)
        if overdue is True:
            now = self.clock()
            docs = [d for d in docs if self._is_handover_overdue(d, now)]
            total = len(docs)

        items = [
            _serialize_handover(
                d,
                active_otp=self.repo.get_latest_otp(d["_id"]),
            )
            for d in docs
        ]
        return {
            "items": items,
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_next": page * page_size < total,
        }

    def get_handover_detail(self, actor: AuthenticatedActor, handover_id: str) -> dict[str, Any]:
        doc = self.repo.get_handover(handover_id)
        if doc is None:
            raise CustodyNotFoundError(
                message=f"Handover {handover_id} not found.",
                code="HANDOVER_NOT_FOUND",
            )
        self._assert_can_view_handover(actor, doc)
        latest_otp = self.repo.get_latest_otp(handover_id)
        ledger_entries = self.ledger_service.repo.list_entries_for_handover(handover_id)
        result = _serialize_handover(
            doc,
            active_otp=latest_otp,
            ledger_entry_numbers=[int(e["entry_number"]) for e in ledger_entries],
        )
        result["timeline"] = [_serialize_ledger_entry(e) for e in ledger_entries]
        return result

    def _is_handover_overdue(self, doc: dict[str, Any], now) -> bool:
        status = doc.get("status")
        if status == HandoverStatus.IN_TRANSIT.value and doc.get("sla_shelter_due_at"):
            return ensure_utc(doc["sla_shelter_due_at"]) <= ensure_utc(now)
        if status == HandoverStatus.AWAITING_DONOR_ACK.value and doc.get("sla_donor_due_at"):
            return ensure_utc(doc["sla_donor_due_at"]) <= ensure_utc(now)
        return False

    # ------------------------------------------------------------------
    # 2. CSPRNG OTP generation & Admin unlock
    # ------------------------------------------------------------------

    def generate_otp_for_handover(
        self,
        actor: AuthenticatedActor,
        *,
        handover_id: str,
        idempotency_key: str,
        session: Any = None,
    ) -> dict[str, Any]:
        handover = self.repo.get_handover(handover_id, session=session)
        if handover is None:
            raise CustodyNotFoundError(
                message=f"Handover {handover_id} not found.",
                code="HANDOVER_NOT_FOUND",
            )
        self._assert_donor_owns(actor, handover["donor_id"])

        # Never re-expose plaintext OTP on retry
        if self.repo.get_otp_by_generation_key(idempotency_key, session=session) is not None:
            raise OtpAlreadyIssuedError(idempotency_key)

        if handover.get("status") != HandoverStatus.IN_TRANSIT.value:
            raise InvalidStateTransitionError(
                message=(
                    f"Cannot generate OTP when handover status is '{handover.get('status')}'."
                ),
                details={"handover_id": handover_id, "status": handover.get("status")},
            )

        # Locked OTP MUST be unlocked by Admin first
        if self.repo.get_locked_otp(handover_id, session=session) is not None:
            raise OtpLockedRequiresAdminError(handover_id)

        now = self.clock()
        existing_latest = self.repo.get_latest_otp(handover_id, session=session)
        regeneration_count = int(handover.get("otp_regeneration_count", 0))

        # Check regeneration cap if an OTP was previously generated for this handover
        if existing_latest is not None:
            updated_handover = self.repo.atomic_increment_otp_regeneration(
                handover_id,
                max_regenerations=self.otp_max_regenerations,
                now=now,
                session=session,
            )
            if updated_handover is None:
                raise MaxOtpRegenerationsError(handover_id, self.otp_max_regenerations)
            regeneration_count = int(updated_handover.get("otp_regeneration_count", 0))
            self.repo.supersede_active_or_expired_otps(handover_id, now, session=session)

        otp_code = generate_otp()
        salt_hex = generate_salt_hex()
        otp_hash = hash_otp(otp_code, salt_hex, self.otp_pepper)
        expires_at = now + timedelta(minutes=self.otp_ttl_minutes)
        otp_id = new_id(OTP_ID_PREFIX)

        otp_doc = {
            "_id": otp_id,
            "handover_id": handover_id,
            "otp_salt": salt_hex,
            "otp_hash": otp_hash,
            "status": OtpStatus.ACTIVE.value,
            "failed_attempts": 0,
            "max_attempts": self.otp_max_attempts,
            "expires_at": expires_at,
            "used_at": None,
            "locked_at": None,
            "unlocked_by_admin_id": None,
            "unlocked_at": None,
            "generated_by": actor.user_id,
            "generation_idempotency_key": idempotency_key,
            "created_at": now,
            "updated_at": now,
        }
        self.repo.insert_otp_record(otp_doc, session=session)

        logger.info("OTP generated for handover_id=%s otp_id=%s", handover_id, otp_id)
        return {
            "handover_id": handover_id,
            "otp_id": otp_id,
            "otp_code": otp_code,  # Returned ONCE only, never persisted or logged
            "expires_at": expires_at,
            "max_attempts": self.otp_max_attempts,
            "regeneration_count": regeneration_count,
            "warning": (
                "This OTP is shown ONLY ONCE. Share it directly with the receiving shelter."
            ),
        }

    def admin_unlock_otp(
        self,
        actor: AuthenticatedActor,
        *,
        handover_id: str,
        reason: str | None = None,
        session: Any = None,
    ) -> dict[str, Any]:
        if actor.role != ActorRole.ADMIN.value:
            raise CustodyForbiddenError("Only administrators can unlock a locked OTP.")
        handover = self.repo.get_handover(handover_id, session=session)
        if handover is None:
            raise CustodyNotFoundError(
                message=f"Handover {handover_id} not found.",
                code="HANDOVER_NOT_FOUND",
            )
        unlocked = self.repo.atomic_unlock_otp(
            handover_id,
            admin_user_id=actor.user_id,
            now=self.clock(),
            session=session,
        )
        if unlocked is None:
            raise InvalidStateTransitionError(
                message=f"Handover {handover_id} does not currently have a LOCKED OTP."
            )
        logger.info(
            "Admin %s unlocked OTP %s for handover %s (reason=%s)",
            actor.user_id,
            unlocked["_id"],
            handover_id,
            reason or "",
        )
        return {
            "handover_id": handover_id,
            "otp_id": unlocked["_id"],
            "status": unlocked["status"],
            "unlocked_by_admin_id": actor.user_id,
            "unlocked_at": unlocked["unlocked_at"],
            "message": "OTP unlocked. The donor may now generate a fresh 6-digit OTP.",
        }

    # ------------------------------------------------------------------
    # 3. Shelter Count Submission (ZERO inventory movement!)
    # ------------------------------------------------------------------

    def submit_shelter_count(
        self,
        actor: AuthenticatedActor,
        *,
        handover_id: str,
        otp_code: str,
        received_qty: int,
        note: str | None,
        idempotency_key: str,
        correlation_id: str | None = None,
        session: Any = None,
    ) -> dict[str, Any]:
        req_hash = compute_request_hash(
            {
                "handover_id": handover_id,
                "received_qty": received_qty,
                "note": note,
            }
        )

        # Idempotent replay check (before consuming OTP!)
        existing_by_key = self.repo.get_handover_by_shelter_count_key(
            idempotency_key, session=session
        )
        if existing_by_key is not None:
            if existing_by_key["_id"] != handover_id:
                raise IdempotencyConflictError(idempotency_key)
            if existing_by_key.get("shelter_id") != actor.profile_id:
                raise CustodyForbiddenError()
            if existing_by_key.get("shelter_count_request_hash") != req_hash:
                raise IdempotencyConflictError(idempotency_key)
            return {
                "handover_id": handover_id,
                "status": existing_by_key["status"],
                "shelter_received_qty": int(existing_by_key["shelter_received_qty"]),
                "inventory_moved": False,
                "dispute_reason": existing_by_key.get("dispute_reason"),
                "investigation_id": existing_by_key.get("investigation_id"),
                "ledger_entry_numbers": [],
                "message": "Duplicate request ignored — previously submitted count returned.",
            }

        handover = self.repo.get_handover(handover_id, session=session)
        if handover is None:
            raise CustodyNotFoundError(
                message=f"Handover {handover_id} not found.",
                code="HANDOVER_NOT_FOUND",
            )
        self._assert_shelter_owns(actor, handover["shelter_id"])

        if handover.get("status") != HandoverStatus.IN_TRANSIT.value:
            raise InvalidStateTransitionError(
                message=(
                    f"Cannot submit shelter count when handover status is "
                    f"'{handover.get('status')}'."
                ),
                details={"handover_id": handover_id, "status": handover.get("status")},
            )

        active_otp = self.repo.get_active_otp(handover_id, session=session)
        if active_otp is None:
            if self.repo.get_locked_otp(handover_id, session=session) is not None:
                raise OtpLockedError(handover_id)
            latest = self.repo.get_latest_otp(handover_id, session=session)
            if latest and latest.get("status") == OtpStatus.EXPIRED.value:
                raise OtpExpiredError(handover_id)
            raise CustodyNotFoundError(
                message="No active OTP found for this handover. Ask the donor to generate one.",
                code="OTP_NOT_FOUND",
            )

        now = self.clock()
        expires_at = ensure_utc(active_otp["expires_at"])
        if expires_at <= ensure_utc(now):
            self.repo.mark_otp_expired(active_otp["_id"], now, session=session)
            raise OtpExpiredError(handover_id)

        # Constant-time HMAC verification
        if not verify_otp(
            otp_code,
            active_otp["otp_salt"],
            active_otp["otp_hash"],
            self.otp_pepper,
        ):
            updated_otp, just_locked = self.repo.atomic_record_failed_otp_attempt(
                active_otp["_id"],
                max_attempts=int(active_otp.get("max_attempts", self.otp_max_attempts)),
                now=now,
                session=session,
            )
            if just_locked:
                self.ledger_service.append_event(
                    session,
                    event_type=LedgerEventType.OTP_LOCKED.value,
                    actor_user_id=actor.user_id,
                    actor_role=actor.role,
                    lot_id=handover["lot_id"],
                    shelter_id=handover["shelter_id"],
                    donor_id=handover["donor_id"],
                    reservation_id=handover["reservation_id"],
                    handover_id=handover_id,
                    qty_deltas={},
                    metadata={
                        "otp_id": active_otp["_id"],
                        "failed_attempts": int(updated_otp["failed_attempts"]),
                    },
                    correlation_id=correlation_id,
                )
                raise OtpLockedError(handover_id)
            if updated_otp is None:
                raise OtpLockedError(handover_id)

            attempts_remaining = int(updated_otp["max_attempts"]) - int(
                updated_otp["failed_attempts"]
            )
            if attempts_remaining <= 0:
                raise OtpLockedError(handover_id)
            raise OtpInvalidError(attempts_remaining=attempts_remaining)

        # Atomically consume OTP (single-use)
        consumed = self.repo.atomic_consume_otp(active_otp["_id"], now, session=session)
        if consumed is None:
            raise InvalidStateTransitionError(
                message="This OTP has already been used or invalidated."
            )

        dispatched_qty = int(handover["dispatched_qty"])
        is_over_receipt = received_qty > dispatched_qty
        investigation_id: str | None = None
        dispute_reason: str | None = None

        if is_over_receipt:
            new_status = HandoverStatus.DISPUTED.value
            dispute_reason = DisputeReason.OVER_RECEIPT.value
            sla_donor_due_at = None
            investigation_id = new_id(INVESTIGATION_ID_PREFIX)
        else:
            new_status = HandoverStatus.AWAITING_DONOR_ACK.value
            sla_donor_due_at = now + timedelta(hours=self.sla_hours)

        updated_handover = self.repo.atomic_record_shelter_count(
            handover_id,
            new_status=new_status,
            received_qty=received_qty,
            note=note,
            actor_user_id=actor.user_id,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
            dispute_reason=dispute_reason,
            investigation_id=investigation_id,
            sla_donor_due_at=sla_donor_due_at,
            now=now,
            session=session,
        )
        if updated_handover is None:
            raise InvalidStateTransitionError(
                message="Handover state changed concurrently; count could not be recorded."
            )

        entry_numbers: list[int] = []
        count_entry = self.ledger_service.append_event(
            session,
            event_type=LedgerEventType.SHELTER_COUNT_SUBMITTED.value,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            lot_id=handover["lot_id"],
            shelter_id=handover["shelter_id"],
            donor_id=handover["donor_id"],
            reservation_id=handover["reservation_id"],
            handover_id=handover_id,
            investigation_id=investigation_id,
            qty_deltas={},  # ZERO inventory movement!
            metadata={
                "dispatched_qty": dispatched_qty,
                "shelter_received_qty": received_qty,
                "is_over_receipt": is_over_receipt,
            },
            correlation_id=correlation_id,
        )
        entry_numbers.append(int(count_entry["entry_number"]))

        if is_over_receipt and investigation_id is not None:
            inv_doc = {
                "_id": investigation_id,
                "handover_id": handover_id,
                "lot_id": handover["lot_id"],
                "donor_id": handover["donor_id"],
                "shelter_id": handover["shelter_id"],
                "reason": InvestigationReason.OVER_RECEIPT.value,
                "source_inventory_state": SourceInventoryState.IN_TRANSIT.value,
                "dispatched_qty": dispatched_qty,
                "shelter_received_qty": received_qty,
                "discrepancy_qty": received_qty - dispatched_qty,
                "status": InvestigationStatus.OPEN.value,
                "assigned_admin_id": None,
                "claimed_at": None,
                "resolution": None,
                "created_at": now,
                "updated_at": now,
            }
            self.repo.insert_investigation(inv_doc, session=session)
            disp_entry = self.ledger_service.append_event(
                session,
                event_type=LedgerEventType.DISPUTE_OPENED.value,
                actor_user_id="SYSTEM_CUSTODY",
                actor_role=ActorRole.SYSTEM.value,
                lot_id=handover["lot_id"],
                shelter_id=handover["shelter_id"],
                donor_id=handover["donor_id"],
                reservation_id=handover["reservation_id"],
                handover_id=handover_id,
                investigation_id=investigation_id,
                qty_deltas={},
                metadata={
                    "dispute_reason": DisputeReason.OVER_RECEIPT.value,
                    "dispatched_qty": dispatched_qty,
                    "shelter_received_qty": received_qty,
                },
                correlation_id=correlation_id,
            )
            entry_numbers.append(int(disp_entry["entry_number"]))
            message = (
                "Over-receipt detected (received exceeds dispatched). Handover automatically "
                "disputed for administrator investigation; zero inventory moved."
            )
        else:
            message = "Count recorded. Waiting for donor acknowledgement. Zero inventory moved."

        return {
            "handover_id": handover_id,
            "status": new_status,
            "shelter_received_qty": received_qty,
            "inventory_moved": False,
            "dispute_reason": dispute_reason,
            "investigation_id": investigation_id,
            "ledger_entry_numbers": entry_numbers,
            "message": message,
        }

    # ------------------------------------------------------------------
    # 4. Donor Independent Acknowledgement
    # ------------------------------------------------------------------

    def donor_acknowledge(
        self,
        actor: AuthenticatedActor,
        *,
        handover_id: str,
        decision: DonorDecision,
        note: str | None,
        idempotency_key: str,
        correlation_id: str | None = None,
        session: Any = None,
    ) -> dict[str, Any]:
        req_hash = compute_request_hash(
            {"handover_id": handover_id, "decision": decision.value, "note": note}
        )

        # Idempotent replay check
        existing_by_key = self.repo.get_handover_by_ack_key(idempotency_key, session=session)
        if existing_by_key is not None:
            if existing_by_key["_id"] != handover_id:
                raise IdempotencyConflictError(idempotency_key)
            if existing_by_key.get("donor_id") != actor.profile_id:
                raise CustodyForbiddenError()
            if existing_by_key.get("ack_request_hash") != req_hash:
                raise IdempotencyConflictError(idempotency_key)
            return {
                "handover_id": handover_id,
                "status": existing_by_key["status"],
                "confirmed_delivered_qty": int(existing_by_key.get("confirmed_delivered_qty", 0)),
                "unaccounted_qty": int(existing_by_key.get("unaccounted_qty", 0)),
                "dispute_reason": existing_by_key.get("dispute_reason"),
                "investigation_id": existing_by_key.get("investigation_id"),
                "ledger_entry_numbers": [],
            }

        handover = self.repo.get_handover(handover_id, session=session)
        if handover is None:
            raise CustodyNotFoundError(
                message=f"Handover {handover_id} not found.",
                code="HANDOVER_NOT_FOUND",
            )
        self._assert_donor_owns(actor, handover["donor_id"])

        # Explicit guard: Donor cannot Agree on auto-disputed over-receipt
        if (
            handover.get("status") == HandoverStatus.DISPUTED.value
            and handover.get("dispute_reason") == DisputeReason.OVER_RECEIPT.value
        ):
            raise OverReceiptRequiresAdminError(handover_id)

        if handover.get("status") != HandoverStatus.AWAITING_DONOR_ACK.value:
            raise InvalidStateTransitionError(
                message=(
                    f"Cannot acknowledge handover in status '{handover.get('status')}'."
                ),
                details={"handover_id": handover_id, "status": handover.get("status")},
            )

        now = self.clock()
        dispatched_qty = int(handover["dispatched_qty"])
        received_qty = int(handover["shelter_received_qty"])
        shortfall_qty = dispatched_qty - received_qty
        shelter_request_id = handover.get("shelter_request_id")

        confirmed_delivered = 0
        unaccounted = 0
        dispute_reason: str | None = None
        investigation_id: str | None = None
        inv_reason: str | None = None
        inv_source: str | None = None
        inv_discrepancy = 0
        completed_at = None

        if decision == DonorDecision.DISPUTE:
            new_status = HandoverStatus.DISPUTED.value
            investigation_id = new_id(INVESTIGATION_ID_PREFIX)
            inv_source = SourceInventoryState.IN_TRANSIT.value
            inv_discrepancy = dispatched_qty
            if received_qty == 0:
                dispute_reason = DisputeReason.DISPUTED_ZERO_RECEIVED.value
                inv_reason = InvestigationReason.DISPUTED_ZERO_RECEIVED.value
            else:
                dispute_reason = DisputeReason.DONOR_DISPUTED.value
                inv_reason = InvestigationReason.DONOR_DISPUTED.value
        else:
            # Donor AGREE
            completed_at = now
            if received_qty == dispatched_qty:
                new_status = HandoverStatus.CONFIRMED.value
                confirmed_delivered = dispatched_qty
            elif received_qty > 0:
                new_status = HandoverStatus.CONFIRMED_WITH_SHORTFALL.value
                confirmed_delivered = received_qty
                unaccounted = shortfall_qty
                investigation_id = new_id(INVESTIGATION_ID_PREFIX)
                inv_reason = InvestigationReason.SHORTFALL.value
                inv_source = SourceInventoryState.UNACCOUNTED.value
                inv_discrepancy = shortfall_qty
            else:
                # Zero received & donor agreed
                new_status = HandoverStatus.CONFIRMED_WITH_SHORTFALL.value
                confirmed_delivered = 0
                unaccounted = dispatched_qty
                dispute_reason = DisputeReason.ZERO_RECEIVED.value
                investigation_id = new_id(INVESTIGATION_ID_PREFIX)
                inv_reason = InvestigationReason.ZERO_RECEIVED.value
                inv_source = SourceInventoryState.UNACCOUNTED.value
                inv_discrepancy = dispatched_qty

        # Atomic state transition FIRST (prevents duplicate concurrent movement!)
        updated = self.repo.atomic_record_donor_ack(
            handover_id,
            new_status=new_status,
            decision=decision.value,
            note=note,
            actor_user_id=actor.user_id,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
            confirmed_delivered_qty=confirmed_delivered,
            unaccounted_qty=unaccounted,
            dispute_reason=dispute_reason,
            investigation_id=investigation_id,
            completed_at=completed_at,
            now=now,
            session=session,
        )
        if updated is None:
            raise InvalidStateTransitionError(
                message="Handover was already acknowledged or changed concurrently."
            )

        entry_numbers: list[int] = []

        if decision == DonorDecision.AGREE:
            # Move inventory strictly per outcome matrix
            deltas: dict[str, int] = {"in_transit": -dispatched_qty}
            if confirmed_delivered > 0:
                deltas["delivered"] = confirmed_delivered
            if unaccounted > 0:
                deltas["unaccounted"] = unaccounted
            self.inventory_service.apply_custody_transition(session, handover["lot_id"], deltas)

            if shelter_request_id:
                self.request_service.sync_request_counters(
                    session,
                    shelter_request_id,
                    delta_reserved=0,
                    delta_in_transit=-dispatched_qty,
                    delta_delivered=confirmed_delivered,
                )

            if confirmed_delivered > 0:
                outcome = "PERFECT_MATCH" if unaccounted == 0 else "AGREED_SHORTFALL"
                h_entry = self.ledger_service.append_event(
                    session,
                    event_type=LedgerEventType.HANDOVER_CONFIRMED.value,
                    actor_user_id=actor.user_id,
                    actor_role=actor.role,
                    lot_id=handover["lot_id"],
                    shelter_id=handover["shelter_id"],
                    donor_id=handover["donor_id"],
                    reservation_id=handover["reservation_id"],
                    handover_id=handover_id,
                    investigation_id=investigation_id,
                    qty_deltas={
                        "in_transit": -confirmed_delivered,
                        "delivered": confirmed_delivered,
                    },
                    metadata={"outcome": outcome, "received_qty": received_qty},
                    correlation_id=correlation_id,
                )
                entry_numbers.append(int(h_entry["entry_number"]))

            if unaccounted > 0:
                s_entry = self.ledger_service.append_event(
                    session,
                    event_type=LedgerEventType.SHORTFALL_RECORDED.value,
                    actor_user_id=actor.user_id,
                    actor_role=actor.role,
                    lot_id=handover["lot_id"],
                    shelter_id=handover["shelter_id"],
                    donor_id=handover["donor_id"],
                    reservation_id=handover["reservation_id"],
                    handover_id=handover_id,
                    investigation_id=investigation_id,
                    qty_deltas={"in_transit": -unaccounted, "unaccounted": unaccounted},
                    metadata={
                        "reason": inv_reason,
                        "dispatched_qty": dispatched_qty,
                        "shelter_received_qty": received_qty,
                    },
                    correlation_id=correlation_id,
                )
                entry_numbers.append(int(s_entry["entry_number"]))
        else:
            # DISPUTE: ZERO inventory movement; goods remain frozen in `in_transit`
            d_entry = self.ledger_service.append_event(
                session,
                event_type=LedgerEventType.DISPUTE_OPENED.value,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                lot_id=handover["lot_id"],
                shelter_id=handover["shelter_id"],
                donor_id=handover["donor_id"],
                reservation_id=handover["reservation_id"],
                handover_id=handover_id,
                investigation_id=investigation_id,
                qty_deltas={},
                metadata={
                    "dispute_reason": dispute_reason,
                    "dispatched_qty": dispatched_qty,
                    "shelter_received_qty": received_qty,
                    "donor_note": note,
                },
                correlation_id=correlation_id,
            )
            entry_numbers.append(int(d_entry["entry_number"]))

        if investigation_id is not None and inv_reason is not None and inv_source is not None:
            self.repo.insert_investigation(
                {
                    "_id": investigation_id,
                    "handover_id": handover_id,
                    "lot_id": handover["lot_id"],
                    "donor_id": handover["donor_id"],
                    "shelter_id": handover["shelter_id"],
                    "reason": inv_reason,
                    "source_inventory_state": inv_source,
                    "dispatched_qty": dispatched_qty,
                    "shelter_received_qty": received_qty,
                    "discrepancy_qty": inv_discrepancy,
                    "status": InvestigationStatus.OPEN.value,
                    "assigned_admin_id": None,
                    "claimed_at": None,
                    "resolution": None,
                    "created_at": now,
                    "updated_at": now,
                },
                session=session,
            )

        return {
            "handover_id": handover_id,
            "status": new_status,
            "confirmed_delivered_qty": confirmed_delivered,
            "unaccounted_qty": unaccounted,
            "dispute_reason": dispute_reason,
            "investigation_id": investigation_id,
            "ledger_entry_numbers": entry_numbers,
        }

    # ------------------------------------------------------------------
    # 5. Admin Investigations
    # ------------------------------------------------------------------

    def list_investigations(
        self,
        actor: AuthenticatedActor,
        *,
        status: str | None = None,
        reason: str | None = None,
        assigned_admin_id: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        query: dict[str, Any] = {}
        if actor.role == ActorRole.DONOR.value:
            query["donor_id"] = actor.profile_id or "__none__"
        elif actor.role == ActorRole.SHELTER.value:
            query["shelter_id"] = actor.profile_id or "__none__"
        elif actor.role != ActorRole.ADMIN.value:
            raise CustodyForbiddenError()

        if status:
            query["status"] = status
        if reason:
            query["reason"] = reason
        if assigned_admin_id and actor.role == ActorRole.ADMIN.value:
            query["assigned_admin_id"] = assigned_admin_id

        docs, total = self.repo.list_investigations(query, page=page, page_size=page_size)
        return {
            "items": [_serialize_investigation(d) for d in docs],
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_next": page * page_size < total,
        }

    def get_investigation_detail(
        self, actor: AuthenticatedActor, investigation_id: str
    ) -> dict[str, Any]:
        doc = self.repo.get_investigation(investigation_id)
        if doc is None:
            raise CustodyNotFoundError(
                message=f"Investigation {investigation_id} not found.",
                code="INVESTIGATION_NOT_FOUND",
            )
        if actor.role == ActorRole.DONOR.value and doc.get("donor_id") != actor.profile_id:
            raise CustodyForbiddenError()
        if actor.role == ActorRole.SHELTER.value and doc.get("shelter_id") != actor.profile_id:
            raise CustodyForbiddenError()

        handover = self.repo.get_handover(doc["handover_id"])
        ledger_entries = self.ledger_service.repo.list_entries_for_handover(doc["handover_id"])
        result = _serialize_investigation(doc)
        result["handover"] = _serialize_handover(handover) if handover else None
        result["timeline"] = [_serialize_ledger_entry(e) for e in ledger_entries]
        return result

    def claim_investigation(
        self, actor: AuthenticatedActor, investigation_id: str, *, session: Any = None
    ) -> dict[str, Any]:
        if actor.role != ActorRole.ADMIN.value:
            raise CustodyForbiddenError("Only administrators can claim investigations.")
        existing = self.repo.get_investigation(investigation_id, session=session)
        if existing is None:
            raise CustodyNotFoundError(
                message=f"Investigation {investigation_id} not found.",
                code="INVESTIGATION_NOT_FOUND",
            )
        updated = self.repo.atomic_claim_investigation(
            investigation_id,
            admin_user_id=actor.user_id,
            now=self.clock(),
            session=session,
        )
        if updated is None:
            raise InvalidStateTransitionError(
                message=(
                    f"Investigation {investigation_id} cannot be claimed (status: "
                    f"'{existing.get('status')}')."
                )
            )
        return _serialize_investigation(updated)

    def resolve_investigation(
        self,
        actor: AuthenticatedActor,
        *,
        investigation_id: str,
        found_at_shelter_qty: int,
        returned_to_donor_qty: int,
        confirmed_lost_qty: int,
        evidence_note: str,
        over_receipt_note: str | None = None,
        correlation_id: str | None = None,
        session: Any = None,
    ) -> dict[str, Any]:
        if actor.role != ActorRole.ADMIN.value:
            raise CustodyForbiddenError("Only administrators can resolve investigations.")

        trimmed_evidence = evidence_note.strip()
        if len(trimmed_evidence) < MIN_EVIDENCE_LENGTH:
            raise EvidenceTooShortError(len(trimmed_evidence), MIN_EVIDENCE_LENGTH)

        inv = self.repo.get_investigation(investigation_id, session=session)
        if inv is None:
            raise CustodyNotFoundError(
                message=f"Investigation {investigation_id} not found.",
                code="INVESTIGATION_NOT_FOUND",
            )

        if inv.get("status") != InvestigationStatus.UNDER_REVIEW.value:
            raise InvalidStateTransitionError(
                message=(
                    f"Investigation must be claimed (UNDER_REVIEW) before resolving "
                    f"(current status: '{inv.get('status')}')."
                )
            )
        if inv.get("assigned_admin_id") != actor.user_id:
            raise NotClaimedByYouError(investigation_id)

        source_state = inv["source_inventory_state"]
        dispatched_qty = int(inv["dispatched_qty"])
        received_qty = int(inv["shelter_received_qty"])
        expected_sum = (
            max(0, dispatched_qty - received_qty)
            if source_state == SourceInventoryState.UNACCOUNTED.value
            else dispatched_qty
        )
        actual_sum = found_at_shelter_qty + returned_to_donor_qty + confirmed_lost_qty
        if actual_sum != expected_sum:
            raise InvalidSplitSumError(actual_sum=actual_sum, expected_sum=expected_sum)

        now = self.clock()
        resolution = {
            "found_at_shelter_qty": found_at_shelter_qty,
            "returned_to_donor_qty": returned_to_donor_qty,
            "confirmed_lost_qty": confirmed_lost_qty,
            "over_receipt_note": over_receipt_note,
            "evidence_note": trimmed_evidence,
            "resolved_by_admin_id": actor.user_id,
            "resolved_at": now,
        }

        updated_inv = self.repo.atomic_resolve_investigation(
            investigation_id,
            admin_user_id=actor.user_id,
            resolution=resolution,
            now=now,
            session=session,
        )
        if updated_inv is None:
            raise InvalidStateTransitionError("Investigation could not be resolved concurrently.")

        handover = self.repo.get_handover(inv["handover_id"], session=session)
        lot_id = inv["lot_id"]
        entry_numbers: list[int] = []
        lot_snapshot: dict[str, Any] = {}

        if source_state == SourceInventoryState.UNACCOUNTED.value:
            deltas: dict[str, int] = {"unaccounted": -expected_sum}
            if found_at_shelter_qty > 0:
                deltas["delivered"] = found_at_shelter_qty
            if returned_to_donor_qty > 0:
                deltas["available"] = returned_to_donor_qty
            if confirmed_lost_qty > 0:
                deltas["lost"] = confirmed_lost_qty
            res_tx = self.inventory_service.apply_custody_transition(session, lot_id, deltas)
            lot_snapshot = res_tx.get("lot_snapshot") or {}

            entry = self.ledger_service.append_event(
                session,
                event_type=LedgerEventType.DISCREPANCY_RESOLVED.value,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                lot_id=lot_id,
                shelter_id=inv["shelter_id"],
                donor_id=inv["donor_id"],
                reservation_id=handover["reservation_id"] if handover else None,
                handover_id=inv["handover_id"],
                investigation_id=investigation_id,
                qty_deltas=deltas,
                metadata={
                    "found_at_shelter_qty": found_at_shelter_qty,
                    "returned_to_donor_qty": returned_to_donor_qty,
                    "confirmed_lost_qty": confirmed_lost_qty,
                    "over_receipt_note": over_receipt_note,
                    "evidence_note": trimmed_evidence,
                },
                correlation_id=correlation_id,
            )
            entry_numbers.append(int(entry["entry_number"]))
        else:
            # Source is IN_TRANSIT.
            # Enforce ADR-008: Lost MUST pass through Unaccounted via 2 chained ledger entries!
            if confirmed_lost_qty > 0:
                stage_deltas = {
                    "in_transit": -confirmed_lost_qty,
                    "unaccounted": confirmed_lost_qty,
                }
                self.inventory_service.apply_custody_transition(session, lot_id, stage_deltas)
                stage_entry = self.ledger_service.append_event(
                    session,
                    event_type=LedgerEventType.SHORTFALL_RECORDED.value,
                    actor_user_id=actor.user_id,
                    actor_role=actor.role,
                    lot_id=lot_id,
                    shelter_id=inv["shelter_id"],
                    donor_id=inv["donor_id"],
                    reservation_id=handover["reservation_id"] if handover else None,
                    handover_id=inv["handover_id"],
                    investigation_id=investigation_id,
                    qty_deltas=stage_deltas,
                    metadata={
                        "reason": "DISPUTE_TO_LOST_STAGE",
                        "staged_lost_qty": confirmed_lost_qty,
                    },
                    correlation_id=correlation_id,
                )
                entry_numbers.append(int(stage_entry["entry_number"]))

            final_deltas: dict[str, int] = {}
            in_transit_remaining = found_at_shelter_qty + returned_to_donor_qty
            if in_transit_remaining > 0:
                final_deltas["in_transit"] = -in_transit_remaining
            if confirmed_lost_qty > 0:
                final_deltas["unaccounted"] = -confirmed_lost_qty
                final_deltas["lost"] = confirmed_lost_qty
            if found_at_shelter_qty > 0:
                final_deltas["delivered"] = found_at_shelter_qty
            if returned_to_donor_qty > 0:
                final_deltas["available"] = returned_to_donor_qty

            res_tx = self.inventory_service.apply_custody_transition(session, lot_id, final_deltas)
            lot_snapshot = res_tx.get("lot_snapshot") or {}

            resolve_entry = self.ledger_service.append_event(
                session,
                event_type=LedgerEventType.DISCREPANCY_RESOLVED.value,
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                lot_id=lot_id,
                shelter_id=inv["shelter_id"],
                donor_id=inv["donor_id"],
                reservation_id=handover["reservation_id"] if handover else None,
                handover_id=inv["handover_id"],
                investigation_id=investigation_id,
                qty_deltas=final_deltas,
                metadata={
                    "found_at_shelter_qty": found_at_shelter_qty,
                    "returned_to_donor_qty": returned_to_donor_qty,
                    "confirmed_lost_qty": confirmed_lost_qty,
                    "over_receipt_note": over_receipt_note,
                    "evidence_note": trimmed_evidence,
                },
                correlation_id=correlation_id,
            )
            entry_numbers.append(int(resolve_entry["entry_number"]))

        if handover and handover.get("shelter_request_id"):
            delta_in_transit = (
                -dispatched_qty if source_state == SourceInventoryState.IN_TRANSIT.value else 0
            )
            self.request_service.sync_request_counters(
                session,
                handover["shelter_request_id"],
                delta_reserved=0,
                delta_in_transit=delta_in_transit,
                delta_delivered=found_at_shelter_qty,
            )

        self.repo.mark_handover_resolved(
            inv["handover_id"],
            confirmed_delivered_delta=found_at_shelter_qty,
            final_unaccounted_qty=0,
            now=now,
            session=session,
        )

        return {
            "investigation_id": investigation_id,
            "status": InvestigationStatus.RESOLVED.value,
            "lot_snapshot": lot_snapshot,
            "ledger_entry_numbers": entry_numbers,
            "resolution": resolution,
        }

    # ------------------------------------------------------------------
    # 6. Reconciliation, SLA Overdue & Admin Dashboard Overview
    # ------------------------------------------------------------------

    def get_latest_reconciliation(self) -> dict[str, Any]:
        report = self.repo.get_latest_reconciliation_report()
        if report is None:
            return {
                "status": "NOT_RUN",
                "checked_at": None,
                "lots_checked": 0,
                "ledger_entries_checked": 0,
                "latest_entry_number": 0,
                "discrepancies": [],
            }
        return {k: v for k, v in report.items() if k != "_id"}

    def trigger_reconciliation(self, *, correlation_id: str | None = None) -> dict[str, Any]:
        return run_reconciliation(
            custody_repo=self.repo,
            ledger_repo=self.ledger_service.repo,
            ledger_service=self.ledger_service,
            clock=self.clock,
            correlation_id=correlation_id,
        )

    def get_sla_overdue(self) -> dict[str, Any]:
        now = self.clock()
        shelter_overdue = [
            _serialize_handover(d, active_otp=self.repo.get_latest_otp(d["_id"]))
            for d in self.repo.find_overdue_shelter_handovers(now)
        ]
        donor_overdue = [
            _serialize_handover(d, active_otp=self.repo.get_latest_otp(d["_id"]))
            for d in self.repo.find_overdue_donor_handovers(now)
        ]
        locked_otps = [mask_otp_record(o) for o in self.repo.list_locked_otps()]
        return {
            "checked_at": utc_iso_z(now),
            "sla_hours": self.sla_hours,
            "shelter_count_overdue": shelter_overdue,
            "donor_ack_overdue": donor_overdue,
            "locked_otps": locked_otps,
        }

    def get_admin_dashboard_overview(self) -> dict[str, Any]:
        now = self.clock()
        # Pending verifications (read-only across M1 collections if present)
        pending_donors = self.repo.donors.count_documents({"verification_status": "PENDING"})
        pending_shelters = self.repo.shelters.count_documents({"verification_status": "PENDING"})

        # Global 7-state stock totals (read-only across M2 inventory_lots)
        lots = self.repo.list_all_lots()
        stock_totals = {
            "total_registered_qty": sum(int(l.get("total_registered_qty", 0)) for l in lots),
            "available_qty": sum(int(l.get("available_qty", 0)) for l in lots),
            "reserved_qty": sum(int(l.get("reserved_qty", 0)) for l in lots),
            "in_transit_qty": sum(int(l.get("in_transit_qty", 0)) for l in lots),
            "delivered_qty": sum(int(l.get("delivered_qty", 0)) for l in lots),
            "unaccounted_qty": sum(int(l.get("unaccounted_qty", 0)) for l in lots),
            "withdrawn_qty": sum(int(l.get("withdrawn_qty", 0)) for l in lots),
            "lost_qty": sum(int(l.get("lost_qty", 0)) for l in lots),
            "lots_count": len(lots),
        }

        # Critical/stale shelters (read-only across M3 weather_state if present)
        critical_shelters = self.repo.shelters.count_documents(
            {
                "verification_status": "VERIFIED",
                "weather_state.current_weather_urgency": "CRITICAL",
            }
        )
        open_requests = self.repo.shelter_requests.count_documents(
            {"status": {"$in": ["OPEN", "PARTIALLY_FULFILLED"]}}
        )

        open_disputes = self.repo.investigations.count_documents(
            {
                "status": {
                    "$in": [
                        InvestigationStatus.OPEN.value,
                        InvestigationStatus.UNDER_REVIEW.value,
                    ]
                }
            }
        )
        shelter_overdue = len(self.repo.find_overdue_shelter_handovers(now))
        donor_overdue = len(self.repo.find_overdue_donor_handovers(now))
        locked_otps_count = len(self.repo.list_locked_otps())

        return {
            "generated_at": utc_iso_z(now),
            "verifications": {
                "pending_donors": pending_donors,
                "pending_shelters": pending_shelters,
                "pending_total": pending_donors + pending_shelters,
            },
            "inventory_totals": stock_totals,
            "shelter_alerts": {
                "critical_weather_shelters": critical_shelters,
                "open_requests": open_requests,
            },
            "custody": {
                "open_investigations": open_disputes,
                "sla_shelter_overdue_count": shelter_overdue,
                "sla_donor_overdue_count": donor_overdue,
                "locked_otps_count": locked_otps_count,
            },
            "last_reconciliation": self.get_latest_reconciliation(),
        }
