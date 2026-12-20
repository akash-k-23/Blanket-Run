"""Idempotent demo seed script for Member 2 (Donation & Inventory) + core accounts.

Run from backend/:
    python -m scripts.seed_inventory_demo
"""

from __future__ import annotations

from app.core.database import get_db
from app.core.indexes import ensure_all_indexes
from app.core.security import hash_password
from app.modules.identity.constants import (
    DONORS_COLLECTION,
    SHELTERS_COLLECTION,
    SYSTEM_SETTINGS_COLLECTION,
    USERS_COLLECTION,
    UserRole,
    VerificationStatus,
    default_weather_state,
    utc_now,
)
from app.modules.inventory.constants import (
    COLLECTION_POINTS_COLLECTION,
    INVENTORY_LOTS_COLLECTION,
    RESERVATIONS_COLLECTION,
    ItemCondition,
    ItemType,
    LotStatus,
    ReservationStatus,
)


def seed_demo_data() -> None:
    db = get_db()
    ensure_all_indexes(db)
    now = utc_now()

    # Policy settings
    db[SYSTEM_SETTINGS_COLLECTION].update_one(
        {"_id": "policy_config"},
        {"$setOnInsert": {"require_donor_verification": True, "updated_at": now}},
        upsert=True,
    )

    # Admin user
    admin_id = "usr_demo_admin_001"
    db[USERS_COLLECTION].update_one(
        {"email": "admin@blanketrun.example.org"},
        {
            "$setOnInsert": {
                "_id": admin_id,
                "email": "admin@blanketrun.example.org",
                "password_hash": hash_password("AdminPass123!"),
                "full_name": "Warm Chain Admin",
                "phone": "+91-9800000000",
                "role": UserRole.ADMIN.value,
                "profile_id": None,
                "is_active": True,
                "last_login_at": None,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )

    # Verified Donor
    donor_user_id = "usr_demo_donor_001"
    donor_id = "dnr_demo_001"
    db[USERS_COLLECTION].update_one(
        {"email": "donor@blanketrun.example.org"},
        {
            "$setOnInsert": {
                "_id": donor_user_id,
                "email": "donor@blanketrun.example.org",
                "password_hash": hash_password("DonorPass123!"),
                "full_name": "Asha Menon",
                "phone": "+91-9800000001",
                "role": UserRole.DONOR.value,
                "profile_id": donor_id,
                "is_active": True,
                "last_login_at": None,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )
    db[DONORS_COLLECTION].update_one(
        {"_id": donor_id},
        {
            "$setOnInsert": {
                "_id": donor_id,
                "user_id": donor_user_id,
                "display_name": "Warm Hearts College Drive",
                "donor_type": "ORGANIZATION",
                "organization_reg_no": "CLUB-2026-112",
                "contact_phone": "+91-9800000001",
                "city": "New Delhi",
                "verification_status": VerificationStatus.VERIFIED.value,
                "verified_by": admin_id,
                "verified_at": now,
                "rejection_reason": None,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )

    # Verified Shelter
    shelter_user_id = "usr_demo_shelter_001"
    shelter_id = "shl_demo_001"
    db[USERS_COLLECTION].update_one(
        {"email": "shelter@blanketrun.example.org"},
        {
            "$setOnInsert": {
                "_id": shelter_user_id,
                "email": "shelter@blanketrun.example.org",
                "password_hash": hash_password("ShelterPass123!"),
                "full_name": "Meera Nair",
                "phone": "+91-9811112222",
                "role": UserRole.SHELTER.value,
                "profile_id": shelter_id,
                "is_active": True,
                "last_login_at": None,
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )
    db[SHELTERS_COLLECTION].update_one(
        {"_id": shelter_id},
        {
            "$setOnInsert": {
                "_id": shelter_id,
                "user_id": shelter_user_id,
                "organization_name": "Northgate Winter Shelter",
                "registration_number": "NGO-DL-2021-0491",
                "contact_name": "Meera Nair",
                "contact_phone": "+91-9811112222",
                "address_text": "14 Station Road, Civil Lines",
                "city": "New Delhi",
                "state": "Delhi",
                "postal_code": "110054",
                "latitude": 28.6814,
                "longitude": 77.2219,
                "capacity_beds": 120,
                "verification_status": VerificationStatus.VERIFIED.value,
                "verified_by": admin_id,
                "verified_at": now,
                "rejection_reason": None,
                "weather_state": default_weather_state(),
                "created_at": now,
                "updated_at": now,
            }
        },
        upsert=True,
    )

    # Collection Points
    cp_docs = [
        {
            "_id": "cpt_demo_001",
            "donor_id": donor_id,
            "name": "Engineering Block B Storage",
            "address_text": "Campus Gate 2, Ring Road",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110016",
            "operating_hours": "10:00-19:00",
            "contact_phone": "+91-9800000001",
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": "cpt_demo_002",
            "donor_id": donor_id,
            "name": "Community Hall Annex",
            "address_text": "22 Nehru Place Road",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110019",
            "operating_hours": "09:00-17:00",
            "contact_phone": "+91-9800000001",
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        },
    ]
    for cp in cp_docs:
        db[COLLECTION_POINTS_COLLECTION].update_one(
            {"_id": cp["_id"]}, {"$setOnInsert": cp}, upsert=True
        )

    # Balanced Inventory Lots
    lot_docs = [
        {
            "_id": "lot_demo_001",
            "donor_id": donor_id,
            "collection_point_id": "cpt_demo_001",
            "item_type": ItemType.BLANKET.value,
            "condition": ItemCondition.CLEAN_USED.value,
            "size_label": "ADULT_FREE",
            "description": "Heavy wool blankets packed in bundles of 10",
            "total_registered_qty": 50,
            "available_qty": 25,
            "reserved_qty": 15,
            "in_transit_qty": 0,
            "delivered_qty": 5,
            "unaccounted_qty": 0,
            "withdrawn_qty": 5,
            "lost_qty": 0,
            "version": 4,
            "status": LotStatus.OPEN.value,
            "idempotency_key": "seed-lot-001",
            "idempotency_request_hash": "seed",
            "withdraw_history": [],
            "ledger_entry_number": None,
            "created_at": now,
            "updated_at": now,
        },
        {
            "_id": "lot_demo_002",
            "donor_id": donor_id,
            "collection_point_id": "cpt_demo_002",
            "item_type": ItemType.JACKET.value,
            "condition": ItemCondition.NEW.value,
            "size_label": "L",
            "description": "Insulated fleece-lined winter jackets",
            "total_registered_qty": 30,
            "available_qty": 30,
            "reserved_qty": 0,
            "in_transit_qty": 0,
            "delivered_qty": 0,
            "unaccounted_qty": 0,
            "withdrawn_qty": 0,
            "lost_qty": 0,
            "version": 1,
            "status": LotStatus.OPEN.value,
            "idempotency_key": "seed-lot-002",
            "idempotency_request_hash": "seed",
            "withdraw_history": [],
            "ledger_entry_number": None,
            "created_at": now,
            "updated_at": now,
        },
    ]
    for lot in lot_docs:
        db[INVENTORY_LOTS_COLLECTION].update_one(
            {"_id": lot["_id"]}, {"$setOnInsert": lot}, upsert=True
        )

    # Active Reservation matching lot_demo_001 reserved_qty=15
    res_doc = {
        "_id": "res_demo_001",
        "lot_id": "lot_demo_001",
        "donor_id": donor_id,
        "shelter_id": shelter_id,
        "shelter_request_id": None,
        "item_type": ItemType.BLANKET.value,
        "reserved_qty": 15,
        "dispatched_qty": 0,
        "released_qty": 0,
        "status": ReservationStatus.ACTIVE.value,
        "over_allocated_warning": False,
        "notes": "Bundled for Northgate evening pickup",
        "idempotency_key": "seed-res-001",
        "idempotency_request_hash": "seed",
        "cancelled_reason": None,
        "cancel_idempotency_key": None,
        "cancel_request_hash": None,
        "dispatched_at": None,
        "cancelled_at": None,
        "ledger_entry_number": None,
        "created_at": now,
        "updated_at": now,
    }
    db[RESERVATIONS_COLLECTION].update_one(
        {"_id": res_doc["_id"]}, {"$setOnInsert": res_doc}, upsert=True
    )

    print("Seeded Member 2 demo data successfully.")
    print("Accounts:")
    print("  ADMIN:   admin@blanketrun.example.org / AdminPass123!")
    print("  DONOR:   donor@blanketrun.example.org / DonorPass123!")
    print("  SHELTER: shelter@blanketrun.example.org / ShelterPass123!")


if __name__ == "__main__":
    seed_demo_data()
