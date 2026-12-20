"""Shared enums expected by Member 3 (`shelters`)."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    DONOR = "donor"
    SHELTER = "shelter"
    ADMIN = "admin"


class ItemCategory(StrEnum):
    BLANKET = "blanket"
    JACKET = "jacket"


class RequirementStatus(StrEnum):
    OPEN = "open"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CLOSED = "closed"


class UrgencyLevel(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"
