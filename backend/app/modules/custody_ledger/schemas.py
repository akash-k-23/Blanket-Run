"""Pydantic v2 request and response schemas for Member 4 (Handover, OTP & Honest Ledger)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.custody_ledger.constants import (
    DonorDecision,
    MIN_EVIDENCE_LENGTH,
    OverReceiptNote,
)


# ---------------------------------------------------------------------------
# Request DTOs
# ---------------------------------------------------------------------------


class DispatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reservation_id: str = Field(..., min_length=1, max_length=120)
    dispatched_qty: int = Field(..., ge=1, strict=True)


class GenerateOtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ShelterCountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    otp_code: str = Field(..., pattern=r"^\d{6}$")
    received_qty: int = Field(..., ge=0, strict=True)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def _strip_note(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None


class UnlockOtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class DonorAcknowledgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: DonorDecision
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note")
    @classmethod
    def _strip_note(cls, v: str | None) -> str | None:
        if v is None:
            return None
        stripped = v.strip()
        return stripped or None


class ResolveInvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    found_at_shelter_qty: int = Field(..., ge=0, strict=True)
    returned_to_donor_qty: int = Field(..., ge=0, strict=True)
    confirmed_lost_qty: int = Field(..., ge=0, strict=True)
    evidence_note: str = Field(..., max_length=2000)
    over_receipt_note: OverReceiptNote | None = None

    @field_validator("evidence_note")
    @classmethod
    def _validate_evidence_note(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < MIN_EVIDENCE_LENGTH:
            raise ValueError(
                f"evidence_note must be at least {MIN_EVIDENCE_LENGTH} characters after trimming."
            )
        return trimmed


# ---------------------------------------------------------------------------
# Response DTOs
# ---------------------------------------------------------------------------


class OtpSummary(BaseModel):
    otp_id: str | None = None
    handover_id: str | None = None
    status: str
    failed_attempts: int = 0
    max_attempts: int = 5
    expires_at: datetime | str | None = None
    used_at: datetime | str | None = None
    locked_at: datetime | str | None = None
    unlocked_by_admin_id: str | None = None
    unlocked_at: datetime | str | None = None
    created_at: datetime | str | None = None


class HandoverResponse(BaseModel):
    handover_id: str
    reservation_id: str
    lot_id: str
    donor_id: str
    shelter_id: str
    shelter_request_id: str | None = None
    item_type: str
    reserved_qty_snapshot: int
    dispatched_qty: int
    released_to_available_qty: int = 0
    shelter_received_qty: int | None = None
    shelter_count_note: str | None = None
    shelter_counted_at: datetime | str | None = None
    shelter_counted_by: str | None = None
    donor_decision: str | None = None
    donor_ack_note: str | None = None
    donor_acked_at: datetime | str | None = None
    donor_acked_by: str | None = None
    confirmed_delivered_qty: int = 0
    unaccounted_qty: int = 0
    dispute_reason: str | None = None
    investigation_id: str | None = None
    status: str
    otp_regeneration_count: int = 0
    active_otp: OtpSummary | None = None
    sla_shelter_due_at: datetime | str | None = None
    sla_shelter_overdue_notified_at: datetime | str | None = None
    sla_donor_due_at: datetime | str | None = None
    sla_donor_overdue_notified_at: datetime | str | None = None
    dispatched_at: datetime | str | None = None
    completed_at: datetime | str | None = None
    version: int = 1
    created_at: datetime | str | None = None
    updated_at: datetime | str | None = None
    ledger_entry_numbers: list[int] = Field(default_factory=list)


class GenerateOtpResponse(BaseModel):
    handover_id: str
    otp_id: str
    otp_code: str
    expires_at: datetime | str
    max_attempts: int
    regeneration_count: int
    warning: str = "This OTP is shown ONLY ONCE. Share it directly with the receiving shelter."


class ShelterCountResponse(BaseModel):
    handover_id: str
    status: str
    shelter_received_qty: int
    inventory_moved: bool = False
    dispute_reason: str | None = None
    investigation_id: str | None = None
    ledger_entry_numbers: list[int] = Field(default_factory=list)
    message: str


class DonorAcknowledgeResponse(BaseModel):
    handover_id: str
    status: str
    confirmed_delivered_qty: int
    unaccounted_qty: int
    dispute_reason: str | None = None
    investigation_id: str | None = None
    ledger_entry_numbers: list[int] = Field(default_factory=list)


class LedgerEntryResponse(BaseModel):
    entry_id: str
    entry_number: int
    prev_hash: str
    entry_hash: str
    hash_version: str
    event_type: str
    actor_user_id: str
    actor_role: str
    lot_id: str | None = None
    shelter_id: str | None = None
    donor_id: str | None = None
    reservation_id: str | None = None
    handover_id: str | None = None
    investigation_id: str | None = None
    qty_deltas: dict[str, int] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None
    occurred_at: str
    created_at: datetime | str | None = None


class VerifyChainResponse(BaseModel):
    valid: bool
    entries_checked: int
    latest_entry_number: int
    latest_hash: str
    broken_at_entry: int | None = None
    discrepancies: list[dict[str, Any]] = Field(default_factory=list)


class PaginatedResponse(BaseModel):
    items: list[Any]
    page: int
    page_size: int
    total: int
    has_next: bool
