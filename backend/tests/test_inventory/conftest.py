from __future__ import annotations

import os
from typing import Any

# Configure test env BEFORE importing app settings
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-member2-inventory-tests-32chars")
os.environ.setdefault("MONGODB_URI", "mongodb://127.0.0.1:27017")
os.environ["MONGODB_DB_NAME"] = "blanket_run_test"
os.environ["MONGODB_TRANSACTIONS_ENABLED"] = "auto"

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.core.config import get_settings
from app.core.indexes import ensure_all_indexes
from app.core.security import create_access_token, hash_password
from app.main import create_app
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
from app.modules.identity.dependencies import get_database
from app.modules.inventory.dependencies import get_ledger_service, get_request_service
from app.modules.inventory.stubs import RecordingLedgerService

TEST_DB_NAME = "blanket_run_test"


class RecordingRequestService:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def sync_request_counters(
        self,
        session: Any,
        request_id: str,
        *,
        delta_reserved: int = 0,
        delta_in_transit: int = 0,
        delta_delivered: int = 0,
    ) -> dict[str, Any] | None:
        call = {
            "request_id": request_id,
            "delta_reserved": delta_reserved,
            "delta_in_transit": delta_in_transit,
            "delta_delivered": delta_delivered,
        }
        self.calls.append(call)
        return call


@pytest.fixture(scope="session")
def mongo_client():
    get_settings.cache_clear()
    client = MongoClient("mongodb://127.0.0.1:27017", tz_aware=True, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    yield client
    client.close()


@pytest.fixture()
def test_db(mongo_client):
    assert TEST_DB_NAME.endswith("_test"), "Safety check: tests must use *_test database!"
    mongo_client.drop_database(TEST_DB_NAME)
    db = mongo_client[TEST_DB_NAME]
    ensure_all_indexes(db)
    now = utc_now()
    db[SYSTEM_SETTINGS_COLLECTION].insert_one(
        {"_id": "policy_config", "require_donor_verification": True, "updated_at": now}
    )
    yield db
    mongo_client.drop_database(TEST_DB_NAME)


@pytest.fixture()
def ledger_stub() -> RecordingLedgerService:
    return RecordingLedgerService()


@pytest.fixture()
def request_stub() -> RecordingRequestService:
    return RecordingRequestService()


@pytest.fixture()
def app(test_db, ledger_stub, request_stub):
    application = create_app()
    application.dependency_overrides[get_database] = lambda: test_db
    application.dependency_overrides[get_ledger_service] = lambda: ledger_stub
    application.dependency_overrides[get_request_service] = lambda: request_stub
    return application


@pytest.fixture()
def client(app):
    return TestClient(app)


@pytest.fixture()
def seeded_actors(test_db) -> dict[str, Any]:
    now = utc_now()
    pw_hash = hash_password("TestPass123!")

    actors = {}

    def _seed_user(uid: str, email: str, role: str, name: str, profile_id: str | None = None):
        test_db[USERS_COLLECTION].insert_one(
            {
                "_id": uid,
                "email": email,
                "password_hash": pw_hash,
                "full_name": name,
                "phone": "+91-9800000000",
                "role": role,
                "profile_id": profile_id,
                "is_active": True,
                "last_login_at": None,
                "created_at": now,
                "updated_at": now,
            }
        )
        return {"Authorization": f"Bearer {create_access_token(uid, role)}"}

    # Admin
    actors["admin_headers"] = _seed_user("usr_admin", "admin@example.org", UserRole.ADMIN.value, "Admin")

    # Verified Donor A
    actors["donor_a_id"] = "dnr_a"
    actors["donor_a_headers"] = _seed_user("usr_donor_a", "donora@example.org", UserRole.DONOR.value, "Donor A", "dnr_a")
    test_db[DONORS_COLLECTION].insert_one(
        {
            "_id": "dnr_a",
            "user_id": "usr_donor_a",
            "display_name": "Donor A Drive",
            "donor_type": "ORGANIZATION",
            "organization_reg_no": "REG-A",
            "contact_phone": "+91-9800000001",
            "city": "New Delhi",
            "verification_status": VerificationStatus.VERIFIED.value,
            "verified_by": "usr_admin",
            "verified_at": now,
            "rejection_reason": None,
            "created_at": now,
            "updated_at": now,
        }
    )

    # Verified Donor B (for IDOR tests)
    actors["donor_b_id"] = "dnr_b"
    actors["donor_b_headers"] = _seed_user("usr_donor_b", "donorb@example.org", UserRole.DONOR.value, "Donor B", "dnr_b")
    test_db[DONORS_COLLECTION].insert_one(
        {
            "_id": "dnr_b",
            "user_id": "usr_donor_b",
            "display_name": "Donor B Drive",
            "donor_type": "INDIVIDUAL",
            "organization_reg_no": None,
            "contact_phone": "+91-9800000002",
            "city": "New Delhi",
            "verification_status": VerificationStatus.VERIFIED.value,
            "verified_by": "usr_admin",
            "verified_at": now,
            "rejection_reason": None,
            "created_at": now,
            "updated_at": now,
        }
    )

    # Pending Donor
    actors["donor_pending_id"] = "dnr_pending"
    actors["donor_pending_headers"] = _seed_user(
        "usr_donor_pending", "donorp@example.org", UserRole.DONOR.value, "Pending Donor", "dnr_pending"
    )
    test_db[DONORS_COLLECTION].insert_one(
        {
            "_id": "dnr_pending",
            "user_id": "usr_donor_pending",
            "display_name": "Pending Drive",
            "donor_type": "INDIVIDUAL",
            "organization_reg_no": None,
            "contact_phone": "+91-9800000003",
            "city": "New Delhi",
            "verification_status": VerificationStatus.PENDING.value,
            "verified_by": None,
            "verified_at": None,
            "rejection_reason": None,
            "created_at": now,
            "updated_at": now,
        }
    )

    # Verified Shelter
    actors["shelter_verified_id"] = "shl_verified"
    actors["shelter_verified_headers"] = _seed_user(
        "usr_shelter_v", "shelterv@example.org", UserRole.SHELTER.value, "Verified Shelter", "shl_verified"
    )
    test_db[SHELTERS_COLLECTION].insert_one(
        {
            "_id": "shl_verified",
            "user_id": "usr_shelter_v",
            "organization_name": "Northgate Shelter",
            "registration_number": "NGO-001",
            "contact_name": "Meera",
            "contact_phone": "+91-9811111111",
            "address_text": "14 Station Road",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110054",
            "latitude": 28.68,
            "longitude": 77.22,
            "capacity_beds": 100,
            "verification_status": VerificationStatus.VERIFIED.value,
            "verified_by": "usr_admin",
            "verified_at": now,
            "rejection_reason": None,
            "weather_state": default_weather_state(),
            "created_at": now,
            "updated_at": now,
        }
    )

    # Pending Shelter
    actors["shelter_pending_id"] = "shl_pending"
    _seed_user("usr_shelter_p", "shelterp@example.org", UserRole.SHELTER.value, "Pending Shelter", "shl_pending")
    test_db[SHELTERS_COLLECTION].insert_one(
        {
            "_id": "shl_pending",
            "user_id": "usr_shelter_p",
            "organization_name": "Pending Shelter",
            "registration_number": "NGO-002",
            "contact_name": "Ravi",
            "contact_phone": "+91-9822222222",
            "address_text": "22 Main St",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110001",
            "latitude": 28.61,
            "longitude": 77.20,
            "capacity_beds": 40,
            "verification_status": VerificationStatus.PENDING.value,
            "verified_by": None,
            "verified_at": None,
            "rejection_reason": None,
            "weather_state": default_weather_state(),
            "created_at": now,
            "updated_at": now,
        }
    )

    return actors
