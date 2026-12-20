"""Concrete adapter connecting Member 3's `ShelterVerificationPort` to Member 1 (`identity`)."""

from __future__ import annotations

from typing import Any

from pymongo.database import Database

from app.modules.identity.constants import VerificationStatus
from app.modules.identity.repository import IdentityRepository


class IdentityShelterVerificationAdapter:
    """Reads shelter verification & location strictly via Member 1's `IdentityRepository`."""

    def __init__(self, db: Database) -> None:
        self._identity_repo = IdentityRepository(db)

    def is_shelter_verified(self, shelter_id: str) -> bool:
        doc = self._identity_repo.get_shelter_by_id(shelter_id)
        if not doc:
            return False
        return doc.get("verification_status") == VerificationStatus.VERIFIED.value

    def get_shelter_location(self, shelter_id: str) -> dict[str, Any] | None:
        doc = self._identity_repo.get_shelter_by_id(shelter_id)
        if not doc:
            return None
        return {
            "shelter_id": doc["_id"],
            "shelter_name": doc.get("organization_name"),
            "latitude": doc.get("latitude"),
            "longitude": doc.get("longitude"),
            "address": doc.get("address_text"),
            "city": doc.get("city"),
            "state": doc.get("state"),
            "postal_code": doc.get("postal_code"),
            "country": "India",
            "location_updated_at": doc.get("updated_at"),
        }

    def get_shelter_by_user_id(self, user_id: str) -> str | None:
        doc = self._identity_repo.get_shelter_by_user_id(user_id)
        return str(doc["_id"]) if doc else None
