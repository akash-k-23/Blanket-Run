"""MongoDB repositories and index definitions for Member 4.

IMPORTANT:
`LedgerRepository` is strictly APPEND-ONLY: it exposes zero update/delete methods
on `ledger_entries`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.modules.custody_ledger.constants import (
    ACTIVE_IN_TRANSIT_HANDOVER_STATUSES,
    DONORS_COLLECTION,
    GENESIS_PREV_HASH,
    HANDOVERS_COLLECTION,
    INVENTORY_LOTS_COLLECTION,
    INVESTIGATIONS_COLLECTION,
    LAST_RECONCILIATION_DOC_ID,
    LEDGER_ENTRIES_COLLECTION,
    LEDGER_SEQUENCE_DOC_ID,
    OTP_RECORDS_COLLECTION,
    OtpStatus,
    RESERVATIONS_COLLECTION,
    SHELTERS_COLLECTION,
    SHELTER_REQUESTS_COLLECTION,
    SYSTEM_SETTINGS_COLLECTION,
    HandoverStatus,
    InvestigationStatus,
)

try:
    from pymongo import ASCENDING, DESCENDING, ReturnDocument

    _AFTER = ReturnDocument.AFTER
    _BEFORE = ReturnDocument.BEFORE
except ImportError:  # pragma: no cover - fallback for lightweight environments
    ASCENDING = 1
    DESCENDING = -1
    _AFTER = True
    _BEFORE = False


def ensure_indexes(db: Any) -> None:
    """Register all Member 4 indexes per architecture/03_DATABASE_SCHEMA.md."""
    # handovers
    handovers = db[HANDOVERS_COLLECTION]
    handovers.create_index([("reservation_id", ASCENDING)], unique=True, name="uniq_reservation_id")
    handovers.create_index(
        [("dispatch_idempotency_key", ASCENDING)], unique=True, name="uniq_dispatch_idemp"
    )
    handovers.create_index(
        [("shelter_count_idempotency_key", ASCENDING)],
        unique=True,
        sparse=True,
        name="uniq_shelter_count_idemp",
    )
    handovers.create_index(
        [("ack_idempotency_key", ASCENDING)],
        unique=True,
        sparse=True,
        name="uniq_ack_idemp",
    )
    handovers.create_index(
        [("status", ASCENDING), ("sla_shelter_due_at", ASCENDING)],
        name="idx_sla_shelter_due",
    )
    handovers.create_index(
        [("status", ASCENDING), ("sla_donor_due_at", ASCENDING)],
        name="idx_sla_donor_due",
    )
    handovers.create_index(
        [("donor_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="idx_handover_donor_status",
    )
    handovers.create_index(
        [("shelter_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="idx_handover_shelter_status",
    )

    # otp_records (partial unique index guarantees at most ONE ACTIVE OTP per handover!)
    otp_records = db[OTP_RECORDS_COLLECTION]
    otp_records.create_index(
        [("handover_id", ASCENDING), ("status", ASCENDING)],
        name="idx_otp_handover_status",
    )
    otp_records.create_index(
        [("handover_id", ASCENDING)],
        unique=True,
        partialFilterExpression={"status": OtpStatus.ACTIVE.value},
        name="uniq_active_otp_per_handover",
    )
    otp_records.create_index(
        [("generation_idempotency_key", ASCENDING)],
        unique=True,
        name="uniq_otp_gen_idemp",
    )

    # ledger_entries (strictly linear, fork-free chain)
    ledger = db[LEDGER_ENTRIES_COLLECTION]
    ledger.create_index([("entry_number", ASCENDING)], unique=True, name="uniq_ledger_entry_number")
    ledger.create_index([("prev_hash", ASCENDING)], unique=True, name="uniq_ledger_prev_hash")
    ledger.create_index([("entry_hash", ASCENDING)], unique=True, name="uniq_ledger_entry_hash")
    ledger.create_index(
        [("lot_id", ASCENDING), ("entry_number", ASCENDING)],
        name="idx_ledger_lot_entry",
    )
    ledger.create_index(
        [("handover_id", ASCENDING), ("entry_number", ASCENDING)],
        name="idx_ledger_handover_entry",
    )
    ledger.create_index(
        [("shelter_id", ASCENDING), ("entry_number", ASCENDING)],
        name="idx_ledger_shelter_entry",
    )
    ledger.create_index(
        [("event_type", ASCENDING), ("created_at", DESCENDING)],
        name="idx_ledger_event_created",
    )

    # investigations
    investigations = db[INVESTIGATIONS_COLLECTION]
    investigations.create_index(
        [("handover_id", ASCENDING)], unique=True, name="uniq_inv_handover_id"
    )
    investigations.create_index(
        [("status", ASCENDING), ("created_at", ASCENDING)],
        name="idx_inv_status_created",
    )
    investigations.create_index(
        [("assigned_admin_id", ASCENDING), ("status", ASCENDING)],
        name="idx_inv_admin_status",
    )


class LedgerRepository:
    """Strictly append-only repository for `ledger_entries`.

    By design, this class exposes NO update or delete methods on `ledger_entries`.
    """

    def __init__(self, db: Any) -> None:
        self.db = db
        self.entries = db[LEDGER_ENTRIES_COLLECTION]
        self.settings = db[SYSTEM_SETTINGS_COLLECTION]

    def get_latest_entry(self, *, session: Any = None) -> dict[str, Any] | None:
        cursor = self.entries.find({}, session=session).sort("entry_number", DESCENDING).limit(1)
        items = list(cursor)
        return items[0] if items else None

    def get_by_entry_number(
        self, entry_number: int, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.entries.find_one({"entry_number": int(entry_number)}, session=session)

    def get_sequence_doc(self, *, session: Any = None) -> dict[str, Any] | None:
        return self.settings.find_one({"_id": LEDGER_SEQUENCE_DOC_ID}, session=session)

    def reserve_next_sequence(
        self,
        now: datetime,
        *,
        session: Any = None,
    ) -> tuple[int, str]:
        """Atomically advance `system_settings.ledger_sequence` and return `(next_seq, prev_hash)`.

        If the sequence doc does not yet exist, initializes it cleanly from the latest
        existing ledger entry (or genesis 0 / GENESIS_PREV_HASH).
        """
        doc = self.settings.find_one_and_update(
            {"_id": LEDGER_SEQUENCE_DOC_ID},
            {"$inc": {"seq": 1}, "$set": {"updated_at": now}},
            return_document=_AFTER,
            session=session,
        )
        if doc is None:
            latest = self.get_latest_entry(session=session)
            base_seq = int(latest["entry_number"]) if latest else 0
            base_hash = str(latest["entry_hash"]) if latest else GENESIS_PREV_HASH
            try:
                self.settings.insert_one(
                    {
                        "_id": LEDGER_SEQUENCE_DOC_ID,
                        "seq": base_seq,
                        "last_hash": base_hash,
                        "updated_at": now,
                    },
                    session=session,
                )
            except Exception:
                # Another thread initialized it first; fall through to atomic increment.
                pass
            doc = self.settings.find_one_and_update(
                {"_id": LEDGER_SEQUENCE_DOC_ID},
                {"$inc": {"seq": 1}, "$set": {"updated_at": now}},
                return_document=_AFTER,
                session=session,
            )

        next_seq = int(doc["seq"])
        prev_hash = str(doc.get("last_hash") or GENESIS_PREV_HASH)
        if next_seq > 1:
            # Verify prev_hash matches actual predecessor when available
            predecessor = self.get_by_entry_number(next_seq - 1, session=session)
            if predecessor is not None:
                prev_hash = str(predecessor["entry_hash"])
        else:
            prev_hash = GENESIS_PREV_HASH
        return next_seq, prev_hash

    def insert_entry(self, entry: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        """Append a single immutable ledger document (no update/delete allowed)."""
        self.entries.insert_one(entry, session=session)
        return entry

    def update_sequence_last_hash(
        self,
        *,
        entry_number: int,
        entry_hash: str,
        now: datetime,
        session: Any = None,
    ) -> None:
        """Update pointer metadata in `system_settings.ledger_sequence` (never touches entries)."""
        self.settings.update_one(
            {"_id": LEDGER_SEQUENCE_DOC_ID},
            {"$set": {"last_hash": entry_hash, "seq": int(entry_number), "updated_at": now}},
            session=session,
        )

    def find_entries(
        self,
        query: dict[str, Any],
        *,
        page: int = 1,
        page_size: int = 20,
        ascending: bool = False,
    ) -> tuple[list[dict[str, Any]], int]:
        sort_dir = ASCENDING if ascending else DESCENDING
        skip = (page - 1) * page_size
        total = self.entries.count_documents(query)
        items = list(
            self.entries.find(query)
            .sort("entry_number", sort_dir)
            .skip(skip)
            .limit(page_size)
        )
        return items, total

    def list_all_entries_ordered(self) -> list[dict[str, Any]]:
        """Read-only full scan ordered by entry_number ASC for verification & reconciliation."""
        return list(self.entries.find({}).sort("entry_number", ASCENDING))

    def list_entries_for_handover(self, handover_id: str) -> list[dict[str, Any]]:
        return list(
            self.entries.find({"handover_id": handover_id}).sort("entry_number", ASCENDING)
        )


class CustodyRepository:
    """Repository for `handovers`, `otp_records`, `investigations`, and reconciliation reports."""

    def __init__(self, db: Any) -> None:
        self.db = db
        self.handovers = db[HANDOVERS_COLLECTION]
        self.otp_records = db[OTP_RECORDS_COLLECTION]
        self.investigations = db[INVESTIGATIONS_COLLECTION]
        self.settings = db[SYSTEM_SETTINGS_COLLECTION]
        # Read-only / atomic cross-checks for reservations & reconciliation
        self.reservations = db[RESERVATIONS_COLLECTION]
        self.lots = db[INVENTORY_LOTS_COLLECTION]
        self.donors = db[DONORS_COLLECTION]
        self.shelters = db[SHELTERS_COLLECTION]
        self.shelter_requests = db[SHELTER_REQUESTS_COLLECTION]

    # --- Reservations (read + atomic ACTIVE -> DISPATCHED transition) ---

    def get_reservation(self, reservation_id: str, *, session: Any = None) -> dict[str, Any] | None:
        return self.reservations.find_one({"_id": reservation_id}, session=session)

    def atomic_mark_reservation_dispatched(
        self,
        reservation_id: str,
        *,
        dispatched_qty: int,
        released_qty: int,
        now: datetime,
        session: Any = None,
    ) -> dict[str, Any] | None:
        return self.reservations.find_one_and_update(
            {"_id": reservation_id, "status": "ACTIVE"},
            {
                "$set": {
                    "status": "DISPATCHED",
                    "dispatched_qty": int(dispatched_qty),
                    "released_qty": int(released_qty),
                    "dispatched_at": now,
                    "updated_at": now,
                }
            },
            return_document=_AFTER,
            session=session,
        )

    # --- Handovers ---

    def get_handover(self, handover_id: str, *, session: Any = None) -> dict[str, Any] | None:
        return self.handovers.find_one({"_id": handover_id}, session=session)

    def get_handover_by_reservation(
        self, reservation_id: str, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.handovers.find_one({"reservation_id": reservation_id}, session=session)

    def get_handover_by_dispatch_key(
        self, idempotency_key: str, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.handovers.find_one(
            {"dispatch_idempotency_key": idempotency_key}, session=session
        )

    def get_handover_by_shelter_count_key(
        self, idempotency_key: str, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.handovers.find_one(
            {"shelter_count_idempotency_key": idempotency_key}, session=session
        )

    def get_handover_by_ack_key(
        self, idempotency_key: str, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.handovers.find_one({"ack_idempotency_key": idempotency_key}, session=session)

    def insert_handover(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        self.handovers.insert_one(doc, session=session)
        return doc

    def list_handovers(
        self,
        query: dict[str, Any],
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        skip = (page - 1) * page_size
        total = self.handovers.count_documents(query)
        items = list(
            self.handovers.find(query)
            .sort("created_at", DESCENDING)
            .skip(skip)
            .limit(page_size)
        )
        return items, total

    def atomic_record_shelter_count(
        self,
        handover_id: str,
        *,
        new_status: str,
        received_qty: int,
        note: str | None,
        actor_user_id: str,
        idempotency_key: str,
        request_hash: str,
        dispute_reason: str | None,
        investigation_id: str | None,
        sla_donor_due_at: datetime | None,
        now: datetime,
        session: Any = None,
    ) -> dict[str, Any] | None:
        update_set: dict[str, Any] = {
            "status": new_status,
            "shelter_received_qty": int(received_qty),
            "shelter_count_note": note,
            "shelter_counted_at": now,
            "shelter_counted_by": actor_user_id,
            "shelter_count_idempotency_key": idempotency_key,
            "shelter_count_request_hash": request_hash,
            "dispute_reason": dispute_reason,
            "investigation_id": investigation_id,
            "sla_donor_due_at": sla_donor_due_at,
            "updated_at": now,
        }
        return self.handovers.find_one_and_update(
            {"_id": handover_id, "status": HandoverStatus.IN_TRANSIT.value},
            {"$set": update_set, "$inc": {"version": 1}},
            return_document=_AFTER,
            session=session,
        )

    def atomic_record_donor_ack(
        self,
        handover_id: str,
        *,
        new_status: str,
        decision: str,
        note: str | None,
        actor_user_id: str,
        idempotency_key: str,
        request_hash: str,
        confirmed_delivered_qty: int,
        unaccounted_qty: int,
        dispute_reason: str | None,
        investigation_id: str | None,
        completed_at: datetime | None,
        now: datetime,
        session: Any = None,
    ) -> dict[str, Any] | None:
        return self.handovers.find_one_and_update(
            {"_id": handover_id, "status": HandoverStatus.AWAITING_DONOR_ACK.value},
            {
                "$set": {
                    "status": new_status,
                    "donor_decision": decision,
                    "donor_ack_note": note,
                    "donor_acked_at": now,
                    "donor_acked_by": actor_user_id,
                    "ack_idempotency_key": idempotency_key,
                    "ack_request_hash": request_hash,
                    "confirmed_delivered_qty": int(confirmed_delivered_qty),
                    "unaccounted_qty": int(unaccounted_qty),
                    "dispute_reason": dispute_reason,
                    "investigation_id": investigation_id,
                    "completed_at": completed_at,
                    "updated_at": now,
                },
                "$inc": {"version": 1},
            },
            return_document=_AFTER,
            session=session,
        )

    def atomic_increment_otp_regeneration(
        self,
        handover_id: str,
        *,
        max_regenerations: int,
        now: datetime,
        session: Any = None,
    ) -> dict[str, Any] | None:
        return self.handovers.find_one_and_update(
            {
                "_id": handover_id,
                "status": HandoverStatus.IN_TRANSIT.value,
                "otp_regeneration_count": {"$lt": int(max_regenerations)},
            },
            {"$inc": {"otp_regeneration_count": 1, "version": 1}, "$set": {"updated_at": now}},
            return_document=_AFTER,
            session=session,
        )

    def mark_handover_resolved(
        self,
        handover_id: str,
        *,
        confirmed_delivered_delta: int,
        final_unaccounted_qty: int,
        now: datetime,
        session: Any = None,
    ) -> dict[str, Any] | None:
        return self.handovers.find_one_and_update(
            {"_id": handover_id},
            {
                "$set": {
                    "status": HandoverStatus.RESOLVED.value,
                    "unaccounted_qty": int(final_unaccounted_qty),
                    "completed_at": now,
                    "updated_at": now,
                },
                "$inc": {
                    "confirmed_delivered_qty": int(confirmed_delivered_delta),
                    "version": 1,
                },
            },
            return_document=_AFTER,
            session=session,
        )

    def attach_investigation_to_handover(
        self, handover_id: str, investigation_id: str, now: datetime, *, session: Any = None
    ) -> None:
        self.handovers.update_one(
            {"_id": handover_id},
            {"$set": {"investigation_id": investigation_id, "updated_at": now}},
            session=session,
        )

    # --- OTP Records ---

    def get_otp_by_generation_key(
        self, idempotency_key: str, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.otp_records.find_one(
            {"generation_idempotency_key": idempotency_key}, session=session
        )

    def get_active_otp(self, handover_id: str, *, session: Any = None) -> dict[str, Any] | None:
        return self.otp_records.find_one(
            {"handover_id": handover_id, "status": OtpStatus.ACTIVE.value},
            session=session,
        )

    def get_latest_otp(self, handover_id: str, *, session: Any = None) -> dict[str, Any] | None:
        items = list(
            self.otp_records.find({"handover_id": handover_id})
            .sort("created_at", DESCENDING)
            .limit(1)
        )
        return items[0] if items else None

    def get_locked_otp(self, handover_id: str, *, session: Any = None) -> dict[str, Any] | None:
        return self.otp_records.find_one(
            {"handover_id": handover_id, "status": OtpStatus.LOCKED.value},
            session=session,
        )

    def insert_otp_record(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        self.otp_records.insert_one(doc, session=session)
        return doc

    def supersede_active_or_expired_otps(
        self, handover_id: str, now: datetime, *, session: Any = None
    ) -> int:
        res = self.otp_records.update_many(
            {
                "handover_id": handover_id,
                "status": {"$in": [OtpStatus.ACTIVE.value, OtpStatus.EXPIRED.value]},
            },
            {"$set": {"status": OtpStatus.SUPERSEDED.value, "updated_at": now}},
            session=session,
        )
        return int(getattr(res, "modified_count", 0))

    def mark_otp_expired(self, otp_id: str, now: datetime, *, session: Any = None) -> dict[str, Any] | None:
        return self.otp_records.find_one_and_update(
            {"_id": otp_id, "status": OtpStatus.ACTIVE.value},
            {"$set": {"status": OtpStatus.EXPIRED.value, "updated_at": now}},
            return_document=_AFTER,
            session=session,
        )

    def atomic_consume_otp(
        self, otp_id: str, now: datetime, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.otp_records.find_one_and_update(
            {"_id": otp_id, "status": OtpStatus.ACTIVE.value},
            {"$set": {"status": OtpStatus.USED.value, "used_at": now, "updated_at": now}},
            return_document=_AFTER,
            session=session,
        )

    def atomic_record_failed_otp_attempt(
        self,
        otp_id: str,
        *,
        max_attempts: int,
        now: datetime,
        session: Any = None,
    ) -> tuple[dict[str, Any] | None, bool]:
        """Atomically increment failed_attempts without ever exceeding max_attempts.

        Returns `(updated_doc, just_locked)`.
        On the exact Nth failed attempt (`failed_attempts == max_attempts`), atomically
        transitions `status` from `ACTIVE` to `LOCKED` so concurrent guesses cannot bypass
        the cap or emit duplicate `OTP_LOCKED` events.
        """
        updated = self.otp_records.find_one_and_update(
            {
                "_id": otp_id,
                "status": OtpStatus.ACTIVE.value,
                "failed_attempts": {"$lt": int(max_attempts)},
            },
            {"$inc": {"failed_attempts": 1}, "$set": {"updated_at": now}},
            return_document=_AFTER,
            session=session,
        )
        if updated is None:
            return None, False

        just_locked = False
        if int(updated.get("failed_attempts", 0)) >= int(max_attempts):
            locked_doc = self.otp_records.find_one_and_update(
                {"_id": otp_id, "status": OtpStatus.ACTIVE.value},
                {
                    "$set": {
                        "status": OtpStatus.LOCKED.value,
                        "locked_at": now,
                        "updated_at": now,
                    }
                },
                return_document=_AFTER,
                session=session,
            )
            if locked_doc is not None:
                updated = locked_doc
                just_locked = True
        return updated, just_locked

    def atomic_unlock_otp(
        self,
        handover_id: str,
        *,
        admin_user_id: str,
        now: datetime,
        session: Any = None,
    ) -> dict[str, Any] | None:
        return self.otp_records.find_one_and_update(
            {"handover_id": handover_id, "status": OtpStatus.LOCKED.value},
            {
                "$set": {
                    "status": OtpStatus.SUPERSEDED.value,
                    "unlocked_by_admin_id": admin_user_id,
                    "unlocked_at": now,
                    "updated_at": now,
                }
            },
            return_document=_AFTER,
            session=session,
        )

    def list_locked_otps(self) -> list[dict[str, Any]]:
        return list(
            self.otp_records.find({"status": OtpStatus.LOCKED.value}).sort(
                "locked_at", DESCENDING
            )
        )

    # --- Investigations ---

    def get_investigation(self, inv_id: str, *, session: Any = None) -> dict[str, Any] | None:
        return self.investigations.find_one({"_id": inv_id}, session=session)

    def get_investigation_by_handover(
        self, handover_id: str, *, session: Any = None
    ) -> dict[str, Any] | None:
        return self.investigations.find_one({"handover_id": handover_id}, session=session)

    def insert_investigation(self, doc: dict[str, Any], *, session: Any = None) -> dict[str, Any]:
        self.investigations.insert_one(doc, session=session)
        return doc

    def list_investigations(
        self,
        query: dict[str, Any],
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        skip = (page - 1) * page_size
        total = self.investigations.count_documents(query)
        items = list(
            self.investigations.find(query)
            .sort("created_at", ASCENDING)
            .skip(skip)
            .limit(page_size)
        )
        return items, total

    def atomic_claim_investigation(
        self, inv_id: str, *, admin_user_id: str, now: datetime, session: Any = None
    ) -> dict[str, Any] | None:
        return self.investigations.find_one_and_update(
            {"_id": inv_id, "status": InvestigationStatus.OPEN.value},
            {
                "$set": {
                    "status": InvestigationStatus.UNDER_REVIEW.value,
                    "assigned_admin_id": admin_user_id,
                    "claimed_at": now,
                    "updated_at": now,
                }
            },
            return_document=_AFTER,
            session=session,
        )

    def atomic_resolve_investigation(
        self,
        inv_id: str,
        *,
        admin_user_id: str,
        resolution: dict[str, Any],
        now: datetime,
        session: Any = None,
    ) -> dict[str, Any] | None:
        return self.investigations.find_one_and_update(
            {
                "_id": inv_id,
                "status": InvestigationStatus.UNDER_REVIEW.value,
                "assigned_admin_id": admin_user_id,
            },
            {
                "$set": {
                    "status": InvestigationStatus.RESOLVED.value,
                    "resolution": resolution,
                    "updated_at": now,
                }
            },
            return_document=_AFTER,
            session=session,
        )

    # --- SLA Overdue queries & flags (never auto-confirms!) ---

    def find_overdue_shelter_handovers(self, now: datetime) -> list[dict[str, Any]]:
        return list(
            self.handovers.find(
                {
                    "status": HandoverStatus.IN_TRANSIT.value,
                    "sla_shelter_due_at": {"$lte": now},
                }
            ).sort("sla_shelter_due_at", ASCENDING)
        )

    def find_overdue_donor_handovers(self, now: datetime) -> list[dict[str, Any]]:
        return list(
            self.handovers.find(
                {
                    "status": HandoverStatus.AWAITING_DONOR_ACK.value,
                    "sla_donor_due_at": {"$lte": now},
                }
            ).sort("sla_donor_due_at", ASCENDING)
        )

    def mark_shelter_sla_notified(self, handover_id: str, now: datetime) -> dict[str, Any] | None:
        return self.handovers.find_one_and_update(
            {
                "_id": handover_id,
                "status": HandoverStatus.IN_TRANSIT.value,
                "sla_shelter_overdue_notified_at": None,
            },
            {"$set": {"sla_shelter_overdue_notified_at": now, "updated_at": now}},
            return_document=_AFTER,
        )

    def mark_donor_sla_notified(self, handover_id: str, now: datetime) -> dict[str, Any] | None:
        return self.handovers.find_one_and_update(
            {
                "_id": handover_id,
                "status": HandoverStatus.AWAITING_DONOR_ACK.value,
                "sla_donor_overdue_notified_at": None,
            },
            {"$set": {"sla_donor_overdue_notified_at": now, "updated_at": now}},
            return_document=_AFTER,
        )

    # --- Reconciliation report storage (read-only over business collections) ---

    def save_reconciliation_report(self, report: dict[str, Any]) -> dict[str, Any]:
        doc = {**report, "_id": LAST_RECONCILIATION_DOC_ID}
        existing = self.settings.find_one({"_id": LAST_RECONCILIATION_DOC_ID})
        if existing is None:
            self.settings.insert_one(doc)
        else:
            self.settings.replace_one({"_id": LAST_RECONCILIATION_DOC_ID}, doc)
        return doc

    def get_latest_reconciliation_report(self) -> dict[str, Any] | None:
        return self.settings.find_one({"_id": LAST_RECONCILIATION_DOC_ID})

    def list_all_lots(self) -> list[dict[str, Any]]:
        return list(self.lots.find({}))

    def list_active_reservations(self) -> list[dict[str, Any]]:
        return list(self.reservations.find({"status": "ACTIVE"}))

    def list_active_in_transit_handovers(self) -> list[dict[str, Any]]:
        return list(
            self.handovers.find({"status": {"$in": list(ACTIVE_IN_TRANSIT_HANDOVER_STATUSES)}})
        )

    def list_open_unaccounted_investigations(self) -> list[dict[str, Any]]:
        return list(
            self.investigations.find(
                {
                    "status": {
                        "$in": [
                            InvestigationStatus.OPEN.value,
                            InvestigationStatus.UNDER_REVIEW.value,
                        ]
                    },
                    "source_inventory_state": "UNACCOUNTED",
                }
            )
        )
