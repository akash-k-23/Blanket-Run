"""Constants, enums, prefixes, and invariant helpers for Member 2 (Donation & Inventory)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4


class ItemType(StrEnum):
    BLANKET = "BLANKET"
    JACKET = "JACKET"


class ItemCondition(StrEnum):
    NEW = "NEW"
    CLEAN_USED = "CLEAN_USED"


class LotStatus(StrEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class ReservationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    DISPATCHED = "DISPATCHED"
    CANCELLED = "CANCELLED"


# MongoDB collection names (architecture/03_DATABASE_SCHEMA.md)
COLLECTION_POINTS_COLLECTION = "collection_points"
INVENTORY_LOTS_COLLECTION = "inventory_lots"
RESERVATIONS_COLLECTION = "reservations"
SHELTER_REQUESTS_COLLECTION = "shelter_requests"

# Prefixed UUID identifiers
COLLECTION_POINT_ID_PREFIX = "cpt"
LOT_ID_PREFIX = "lot"
RESERVATION_ID_PREFIX = "res"

# The 7 mutually exclusive inventory states (architecture/06_INVENTORY_STATE_MACHINE.md)
INVENTORY_STATE_FIELDS = (
    "available_qty",
    "reserved_qty",
    "in_transit_qty",
    "delivered_qty",
    "unaccounted_qty",
    "withdrawn_qty",
    "lost_qty",
)

# Short key mapping accepted by apply_custody_transition() for Member 4 convenience
SHORT_STATE_TO_FIELD: dict[str, str] = {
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

ACTIVE_PIPELINE_FIELDS = (
    "available_qty",
    "reserved_qty",
    "in_transit_qty",
    "unaccounted_qty",
)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4()}"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def compute_balance_sum(lot: dict[str, Any]) -> int:
    return sum(int(lot.get(field, 0)) for field in INVENTORY_STATE_FIELDS)


def is_lot_balanced(lot: dict[str, Any]) -> bool:
    total = int(lot.get("total_registered_qty", 0))
    if any(int(lot.get(field, 0)) < 0 for field in INVENTORY_STATE_FIELDS):
        return False
    return total == compute_balance_sum(lot)


def compute_lot_status(lot: dict[str, Any]) -> str:
    remaining_active = sum(int(lot.get(field, 0)) for field in ACTIVE_PIPELINE_FIELDS)
    return LotStatus.OPEN.value if remaining_active > 0 else LotStatus.CLOSED.value
