from datetime import datetime
from typing import Any
from uuid import uuid4

from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.modules.identity.constants import (
    DONOR_ID_PREFIX,
    DONORS_COLLECTION,
    POLICY_CONFIG_ID,
    SHELTER_ID_PREFIX,
    SHELTERS_COLLECTION,
    SYSTEM_SETTINGS_COLLECTION,
    USER_ID_PREFIX,
    USERS_COLLECTION,
    VerificationStatus,
)


def generate_prefixed_id(prefix: str) -> str:
    return f"{prefix}_{uuid4()}"


def ensure_indexes(db: Any) -> None:
    """Create indexes owned by Member 1 (users, donors, shelters).

    Called by Member 2's shared `app.core.indexes` runner during startup.
    """
    db[USERS_COLLECTION].create_index([("email", ASCENDING)], unique=True)
    db[USERS_COLLECTION].create_index([("role", ASCENDING), ("is_active", ASCENDING)])

    db[DONORS_COLLECTION].create_index([("user_id", ASCENDING)], unique=True)
    db[DONORS_COLLECTION].create_index([("verification_status", ASCENDING)])

    db[SHELTERS_COLLECTION].create_index([("user_id", ASCENDING)], unique=True)
    db[SHELTERS_COLLECTION].create_index(
        [
            ("verification_status", ASCENDING),
            ("weather_state.current_weather_urgency", ASCENDING),
        ]
    )
    db[SHELTERS_COLLECTION].create_index(
        [("city", ASCENDING), ("verification_status", ASCENDING)]
    )


class IdentityRepository:
    """PyMongo repository for Member 1 collections: users, donors, shelters."""

    def __init__(self, db: Any) -> None:
        self._db = db
        self._users = db[USERS_COLLECTION]
        self._donors = db[DONORS_COLLECTION]
        self._shelters = db[SHELTERS_COLLECTION]
        self._settings = db[SYSTEM_SETTINGS_COLLECTION]

    # --- Users ---

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        return self._users.find_one({"_id": user_id})

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        return self._users.find_one({"email": email.strip().lower()})

    def create_user(self, document: dict[str, Any]) -> dict[str, Any]:
        doc = dict(document)
        doc.setdefault("_id", generate_prefixed_id(USER_ID_PREFIX))
        doc["email"] = doc["email"].strip().lower()
        self._users.insert_one(doc)
        return doc

    def delete_user_by_id(self, user_id: str) -> None:
        self._users.delete_one({"_id": user_id})

    def update_user_last_login(self, user_id: str, now: datetime) -> None:
        self._users.update_one(
            {"_id": user_id},
            {"$set": {"last_login_at": now, "updated_at": now}},
        )

    def update_user_fields(
        self,
        user_id: str,
        updates: dict[str, Any],
        now: datetime,
    ) -> dict[str, Any] | None:
        allowed_updates = {
            k: v for k, v in updates.items() if k in {"full_name", "phone", "profile_id"}
        }
        allowed_updates["updated_at"] = now
        return self._users.find_one_and_update(
            {"_id": user_id},
            {"$set": allowed_updates},
            return_document=ReturnDocument.AFTER,
        )

    # --- Donors ---

    def create_donor(self, document: dict[str, Any]) -> dict[str, Any]:
        doc = dict(document)
        doc.setdefault("_id", generate_prefixed_id(DONOR_ID_PREFIX))
        self._donors.insert_one(doc)
        return doc

    def get_donor_by_id(self, donor_id: str) -> dict[str, Any] | None:
        return self._donors.find_one({"_id": donor_id})

    def get_donor_by_user_id(self, user_id: str) -> dict[str, Any] | None:
        return self._donors.find_one({"user_id": user_id})

    def update_donor_fields(
        self,
        donor_id: str,
        user_id: str,
        updates: dict[str, Any],
        now: datetime,
    ) -> dict[str, Any] | None:
        allowed_keys = {
            "display_name",
            "donor_type",
            "organization_reg_no",
            "contact_phone",
            "city",
        }
        safe_updates = {k: v for k, v in updates.items() if k in allowed_keys}
        safe_updates["updated_at"] = now
        return self._donors.find_one_and_update(
            {"_id": donor_id, "user_id": user_id},
            {"$set": safe_updates},
            return_document=ReturnDocument.AFTER,
        )

    def list_donors_by_status(self, status: str) -> list[dict[str, Any]]:
        return list(
            self._donors.find({"verification_status": status}).sort("created_at", ASCENDING)
        )

    def set_donor_verification_decision(
        self,
        donor_id: str,
        *,
        new_status: str,
        admin_user_id: str,
        verified_at: datetime | None,
        rejection_reason: str | None,
        now: datetime,
    ) -> dict[str, Any] | None:
        return self._donors.find_one_and_update(
            {
                "_id": donor_id,
                "verification_status": VerificationStatus.PENDING.value,
            },
            {
                "$set": {
                    "verification_status": new_status,
                    "verified_by": admin_user_id,
                    "verified_at": verified_at,
                    "rejection_reason": rejection_reason,
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    # --- Shelters ---

    def create_shelter(self, document: dict[str, Any]) -> dict[str, Any]:
        doc = dict(document)
        doc.setdefault("_id", generate_prefixed_id(SHELTER_ID_PREFIX))
        self._shelters.insert_one(doc)
        return doc

    def get_shelter_by_id(self, shelter_id: str) -> dict[str, Any] | None:
        return self._shelters.find_one({"_id": shelter_id})

    def get_shelter_by_user_id(self, user_id: str) -> dict[str, Any] | None:
        return self._shelters.find_one({"user_id": user_id})

    def update_shelter_fields(
        self,
        shelter_id: str,
        user_id: str,
        updates: dict[str, Any],
        now: datetime,
    ) -> dict[str, Any] | None:
        allowed_keys = {
            "organization_name",
            "registration_number",
            "contact_name",
            "contact_phone",
            "address_text",
            "city",
            "state",
            "postal_code",
            "latitude",
            "longitude",
            "capacity_beds",
        }
        safe_updates = {k: v for k, v in updates.items() if k in allowed_keys}
        safe_updates["updated_at"] = now
        return self._shelters.find_one_and_update(
            {"_id": shelter_id, "user_id": user_id},
            {"$set": safe_updates},
            return_document=ReturnDocument.AFTER,
        )

    def list_shelters_by_status(self, status: str) -> list[dict[str, Any]]:
        return list(
            self._shelters.find({"verification_status": status}).sort(
                "created_at", ASCENDING
            )
        )

    def list_verified_shelters(
        self,
        *,
        city: str | None = None,
        urgency: str | None = None,
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {
            "verification_status": VerificationStatus.VERIFIED.value
        }
        if city:
            query["city"] = city
        if urgency:
            query["weather_state.current_weather_urgency"] = urgency
        return list(self._shelters.find(query).sort("organization_name", ASCENDING))

    def set_shelter_verification_decision(
        self,
        shelter_id: str,
        *,
        new_status: str,
        admin_user_id: str,
        verified_at: datetime | None,
        rejection_reason: str | None,
        now: datetime,
    ) -> dict[str, Any] | None:
        return self._shelters.find_one_and_update(
            {
                "_id": shelter_id,
                "verification_status": VerificationStatus.PENDING.value,
            },
            {
                "$set": {
                    "verification_status": new_status,
                    "verified_by": admin_user_id,
                    "verified_at": verified_at,
                    "rejection_reason": rejection_reason,
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )

    # --- Policy lookup (read-only shared collection) ---

    def get_require_donor_verification(self) -> bool:
        config_doc = self._settings.find_one({"_id": POLICY_CONFIG_ID})
        if config_doc is None:
            return True
        return bool(config_doc.get("require_donor_verification", True))


__all__ = ["DuplicateKeyError", "IdentityRepository", "ensure_indexes", "generate_prefixed_id"]
