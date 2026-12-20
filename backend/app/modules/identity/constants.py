from datetime import datetime, timezone
from enum import StrEnum
from typing import Any


class UserRole(StrEnum):
    DONOR = "DONOR"
    SHELTER = "SHELTER"
    ADMIN = "ADMIN"


class VerificationStatus(StrEnum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class DonorType(StrEnum):
    INDIVIDUAL = "INDIVIDUAL"
    ORGANIZATION = "ORGANIZATION"


class VerificationDecision(StrEnum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class UrgencyLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


# MongoDB collection names (architecture/03_DATABASE_SCHEMA.md)
USERS_COLLECTION = "users"
DONORS_COLLECTION = "donors"
SHELTERS_COLLECTION = "shelters"
SYSTEM_SETTINGS_COLLECTION = "system_settings"

# Prefixed UUID identifier prefixes (architecture/03_DATABASE_SCHEMA.md)
USER_ID_PREFIX = "usr"
DONOR_ID_PREFIX = "dnr"
SHELTER_ID_PREFIX = "shl"

POLICY_CONFIG_ID = "policy_config"
PROFILE_REQUIRED_STATUS = "PROFILE_REQUIRED"
MIN_REJECTION_REASON_LENGTH = 10

PUBLIC_REGISTRATION_ROLES = frozenset({UserRole.DONOR, UserRole.SHELTER})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def default_weather_state() -> dict[str, Any]:
    return {
        "current_weather_urgency": UrgencyLevel.LOW.value,
        "last_forecast_min_temp_c": None,
        "pending_lower_urgency": None,
        "consecutive_lower_count": 0,
        "consecutive_failures": 0,
        "last_successful_at": None,
        "last_attempt_at": None,
        "last_error": None,
        "provider": None,
    }
