"""Constants, enums, prefixes, and deterministic helpers for Member 4."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4


class HandoverStatus(StrEnum):
    IN_TRANSIT = "IN_TRANSIT"
    AWAITING_DONOR_ACK = "AWAITING_DONOR_ACK"
    CONFIRMED = "CONFIRMED"
    CONFIRMED_WITH_SHORTFALL = "CONFIRMED_WITH_SHORTFALL"
    DISPUTED = "DISPUTED"
    RESOLVED = "RESOLVED"


class OtpStatus(StrEnum):
    ACTIVE = "ACTIVE"
    USED = "USED"
    EXPIRED = "EXPIRED"
    LOCKED = "LOCKED"
    SUPERSEDED = "SUPERSEDED"


class DonorDecision(StrEnum):
    AGREE = "AGREE"
    DISPUTE = "DISPUTE"


class DisputeReason(StrEnum):
    OVER_RECEIPT = "OVER_RECEIPT"
    DONOR_DISPUTED = "DONOR_DISPUTED"
    ZERO_RECEIVED = "ZERO_RECEIVED"
    DISPUTED_ZERO_RECEIVED = "DISPUTED_ZERO_RECEIVED"


class InvestigationReason(StrEnum):
    SHORTFALL = "SHORTFALL"
    ZERO_RECEIVED = "ZERO_RECEIVED"
    OVER_RECEIPT = "OVER_RECEIPT"
    DONOR_DISPUTED = "DONOR_DISPUTED"
    DISPUTED_ZERO_RECEIVED = "DISPUTED_ZERO_RECEIVED"


class SourceInventoryState(StrEnum):
    IN_TRANSIT = "IN_TRANSIT"
    UNACCOUNTED = "UNACCOUNTED"


class InvestigationStatus(StrEnum):
    OPEN = "OPEN"
    UNDER_REVIEW = "UNDER_REVIEW"
    RESOLVED = "RESOLVED"


class OverReceiptNote(StrEnum):
    COUNTING_ERROR = "COUNTING_ERROR"
    EXTRA_UNLOGGED_UNITS = "EXTRA_UNLOGGED_UNITS"
    WRONG_LOT_MIXUP = "WRONG_LOT_MIXUP"


class LedgerEventType(StrEnum):
    LOT_REGISTERED = "LOT_REGISTERED"
    STOCK_RESERVED = "STOCK_RESERVED"
    RESERVATION_RELEASED = "RESERVATION_RELEASED"
    STOCK_WITHDRAWN = "STOCK_WITHDRAWN"
    STOCK_DISPATCHED = "STOCK_DISPATCHED"
    PARTIAL_DISPATCH_RELEASE = "PARTIAL_DISPATCH_RELEASE"
    OTP_LOCKED = "OTP_LOCKED"
    SHELTER_COUNT_SUBMITTED = "SHELTER_COUNT_SUBMITTED"
    HANDOVER_CONFIRMED = "HANDOVER_CONFIRMED"
    SHORTFALL_RECORDED = "SHORTFALL_RECORDED"
    DISPUTE_OPENED = "DISPUTE_OPENED"
    DISCREPANCY_RESOLVED = "DISCREPANCY_RESOLVED"
    URGENCY_CHANGED = "URGENCY_CHANGED"
    RECONCILIATION_MISMATCH = "RECONCILIATION_MISMATCH"


class ActorRole(StrEnum):
    DONOR = "DONOR"
    SHELTER = "SHELTER"
    ADMIN = "ADMIN"
    SYSTEM = "SYSTEM"


class ReconciliationStatus(StrEnum):
    HEALTHY = "HEALTHY"
    MISMATCH_FOUND = "MISMATCH_FOUND"


class DiscrepancyCode(StrEnum):
    LOT_BALANCE_MISMATCH = "LOT_BALANCE_MISMATCH"
    NEGATIVE_STOCK = "NEGATIVE_STOCK"
    LEDGER_SNAPSHOT_DRIFT = "LEDGER_SNAPSHOT_DRIFT"
    LEDGER_SEQUENCE_GAP = "LEDGER_SEQUENCE_GAP"
    LEDGER_PREV_HASH_BROKEN = "LEDGER_PREV_HASH_BROKEN"
    LEDGER_HASH_TAMPERED = "LEDGER_HASH_TAMPERED"
    RESERVATION_SUM_MISMATCH = "RESERVATION_SUM_MISMATCH"
    IN_TRANSIT_SUM_MISMATCH = "IN_TRANSIT_SUM_MISMATCH"
    UNACCOUNTED_SUM_MISMATCH = "UNACCOUNTED_SUM_MISMATCH"


# MongoDB collection names (architecture/03_DATABASE_SCHEMA.md)
HANDOVERS_COLLECTION = "handovers"
OTP_RECORDS_COLLECTION = "otp_records"
LEDGER_ENTRIES_COLLECTION = "ledger_entries"
INVESTIGATIONS_COLLECTION = "investigations"
SYSTEM_SETTINGS_COLLECTION = "system_settings"

# Cross-module read-only collection names (reconciliation / overview)
INVENTORY_LOTS_COLLECTION = "inventory_lots"
RESERVATIONS_COLLECTION = "reservations"
DONORS_COLLECTION = "donors"
SHELTERS_COLLECTION = "shelters"
SHELTER_REQUESTS_COLLECTION = "shelter_requests"

# system_settings document IDs owned by M4
LEDGER_SEQUENCE_DOC_ID = "ledger_sequence"
LAST_RECONCILIATION_DOC_ID = "last_reconciliation"

# Prefixed UUID identifiers
HANDOVER_ID_PREFIX = "hnd"
OTP_ID_PREFIX = "otp"
LEDGER_ID_PREFIX = "ldg"
INVESTIGATION_ID_PREFIX = "inv"
RECONCILIATION_RUN_PREFIX = "rec"

# Business policy defaults (architecture/07 & 08)
GENESIS_PREV_HASH = "0" * 64
HASH_VERSION = "v1"
OTP_TTL_MINUTES = 15
OTP_MAX_ATTEMPTS = 5
OTP_MAX_REGENERATIONS = 5
SLA_OVERDUE_HOURS = 24
MIN_EVIDENCE_LENGTH = 20

# Inventory 7-state fields for reconciliation replay
SHORT_TO_LOT_FIELD: dict[str, str] = {
    "available": "available_qty",
    "reserved": "reserved_qty",
    "in_transit": "in_transit_qty",
    "delivered": "delivered_qty",
    "unaccounted": "unaccounted_qty",
    "withdrawn": "withdrawn_qty",
    "lost": "lost_qty",
    "available_qty": "available_qty",
    "reserved_qty": "reserved_qty",
    "in_transit_qty": "in_transit_qty",
    "delivered_qty": "delivered_qty",
    "unaccounted_qty": "unaccounted_qty",
    "withdrawn_qty": "withdrawn_qty",
    "lost_qty": "lost_qty",
}

INVENTORY_STATE_FIELDS = (
    "available_qty",
    "reserved_qty",
    "in_transit_qty",
    "delivered_qty",
    "unaccounted_qty",
    "withdrawn_qty",
    "lost_qty",
)

# Handover statuses whose dispatched_qty must still reside in inventory_lots.in_transit_qty
ACTIVE_IN_TRANSIT_HANDOVER_STATUSES = (
    HandoverStatus.IN_TRANSIT.value,
    HandoverStatus.AWAITING_DONOR_ACK.value,
    HandoverStatus.DISPUTED.value,
)

# Sensitive keys stripped defensively before persisting ledger metadata
FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "otp_code",
        "otp",
        "otp_hash",
        "otp_salt",
        "password",
        "password_hash",
        "access_token",
        "token",
        "secret",
        "jwt",
    }
)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4()}"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes returned by older PyMongo configs to UTC-aware."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def utc_iso_z(dt: datetime) -> str:
    """Format a UTC datetime as deterministic millisecond ISO-8601 string with 'Z'."""
    normalized = ensure_utc(dt)
    ms = normalized.microsecond // 1000
    return normalized.strftime(f"%Y-%m-%dT%H:%M:%S.{ms:03d}Z")


def compute_request_hash(payload: dict[str, Any]) -> str:
    """Deterministic SHA-256 fingerprint for idempotency conflict detection."""
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
