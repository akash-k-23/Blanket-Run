"""Pydantic v2 request/response DTOs for Member 2 (Donation & Inventory)."""

from __future__ import annotations

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.inventory.constants import (
    ItemCondition,
    ItemType,
    LotStatus,
    ReservationStatus,
)

T = TypeVar("T")


def _strip_required(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Value must not be blank.")
    return cleaned


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
    has_next: bool


# ---------------------------------------------------------------------------
# Collection Points
# ---------------------------------------------------------------------------

class CollectionPointCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=100)
    address_text: str = Field(..., min_length=5, max_length=300)
    city: str = Field(..., min_length=2, max_length=80)
    state: str = Field(..., min_length=2, max_length=80)
    postal_code: str = Field(..., min_length=4, max_length=12)
    operating_hours: str | None = Field(default=None, max_length=100)
    contact_phone: str = Field(..., min_length=7, max_length=20)

    _clean_fields = field_validator("name", "address_text", "city", "state", "postal_code", "contact_phone")(
        _strip_required
    )


class CollectionPointUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    address_text: str | None = Field(default=None, min_length=5, max_length=300)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    state: str | None = Field(default=None, min_length=2, max_length=80)
    postal_code: str | None = Field(default=None, min_length=4, max_length=12)
    operating_hours: str | None = Field(default=None, max_length=100)
    contact_phone: str | None = Field(default=None, min_length=7, max_length=20)
    is_active: bool | None = None


class CollectionPointResponse(BaseModel):
    id: str
    donor_id: str
    name: str
    address_text: str
    city: str
    state: str
    postal_code: str
    operating_hours: str | None = None
    contact_phone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Inventory Lots
# ---------------------------------------------------------------------------

class InventoryLotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    collection_point_id: str = Field(..., min_length=3, max_length=80)
    item_type: ItemType
    condition: ItemCondition
    size_label: str | None = Field(default=None, max_length=40)
    quantity: int = Field(..., ge=1, le=1_000_000)
    description: str | None = Field(default=None, max_length=300)


class InventoryWithdrawRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(..., ge=1, le=1_000_000)
    reason: str = Field(..., min_length=5, max_length=300)

    _clean_reason = field_validator("reason")(_strip_required)


class InventoryLotResponse(BaseModel):
    id: str
    donor_id: str
    collection_point_id: str
    collection_point_name: str | None = None
    item_type: ItemType
    condition: ItemCondition
    size_label: str | None = None
    description: str | None = None
    total_registered_qty: int
    available_qty: int
    reserved_qty: int
    in_transit_qty: int
    delivered_qty: int
    unaccounted_qty: int
    withdrawn_qty: int
    lost_qty: int
    balance_sum: int
    is_balanced: bool
    version: int
    status: LotStatus
    ledger_entry_number: int | None = None
    replayed: bool = False
    created_at: datetime
    updated_at: datetime


class InventorySummaryResponse(BaseModel):
    scope: str  # "DONOR" or "GLOBAL"
    lot_count: int
    open_lot_count: int
    closed_lot_count: int
    total_registered_qty: int
    available_qty: int
    reserved_qty: int
    in_transit_qty: int
    delivered_qty: int
    unaccounted_qty: int
    withdrawn_qty: int
    lost_qty: int
    is_balanced: bool


# ---------------------------------------------------------------------------
# Reservations
# ---------------------------------------------------------------------------

class ReservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lot_id: str = Field(..., min_length=3, max_length=80)
    shelter_id: str = Field(..., min_length=3, max_length=80)
    shelter_request_id: str | None = Field(default=None, max_length=80)
    quantity: int = Field(..., ge=1, le=1_000_000)
    notes: str | None = Field(default=None, max_length=300)


class ReservationCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="Cancelled by donor", min_length=3, max_length=300)

    _clean_reason = field_validator("reason")(_strip_required)


class ReservationResponse(BaseModel):
    id: str
    lot_id: str
    donor_id: str
    shelter_id: str
    shelter_request_id: str | None = None
    item_type: ItemType
    reserved_qty: int
    dispatched_qty: int
    released_qty: int
    status: ReservationStatus
    over_allocated_warning: bool = False
    notes: str | None = None
    cancelled_reason: str | None = None
    dispatched_at: datetime | None = None
    cancelled_at: datetime | None = None
    lot_available_qty: int | None = None
    lot_reserved_qty: int | None = None
    ledger_entry_number: int | None = None
    replayed: bool = False
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Cross-module return DTO (for Member 4)
# ---------------------------------------------------------------------------

class DispatchTransitionResult(BaseModel):
    lot_id: str
    reserved_qty_released: int
    dispatched_qty: int
    returned_to_available_qty: int
    lot_snapshot: dict
