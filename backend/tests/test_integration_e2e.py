"""Full 4-module end-to-end integration test against real local MongoDB.

Exercises the complete live FastAPI app across:
- Member 1 (Identity & Verification)
- Member 2 (Collection Points, Inventory Lots, Atomic Reservations, ReservationCheckAdapter)
- Member 3 (Shelter Requirements & Cold-Night Trigger Urgency)
- Member 4 (Partial Dispatch, One-Time OTP, Two-Party Custody, Investigations, Honest Ledger)
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-full-4-module-e2e-32chars")
os.environ.setdefault("OTP_SECRET_KEY", "test-otp-pepper-for-full-4-module-e2e-32chars")
os.environ["MONGODB_DB_NAME"] = "blanket_run_e2e_test"

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from app.core.config import get_settings
from app.core.database import reset_client
from app.core.indexes import ensure_all_indexes
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.modules.identity.constants import SYSTEM_SETTINGS_COLLECTION, USERS_COLLECTION, UserRole
from app.modules.shelters.schemas import (
    Coordinates,
    CurrentWeatherData,
    CurrentWeatherResponse,
    WeatherMetadata,
)

E2E_DB_NAME = "blanket_run_e2e_test"


@pytest.fixture()
def e2e_client():
    assert E2E_DB_NAME.endswith("_test")
    get_settings.cache_clear()
    reset_client()

    client = MongoClient("mongodb://127.0.0.1:27017", tz_aware=True, serverSelectionTimeoutMS=3000)
    client.drop_database(E2E_DB_NAME)
    db = client[E2E_DB_NAME]
    ensure_all_indexes(db)
    now = datetime.now(timezone.utc)
    db[SYSTEM_SETTINGS_COLLECTION].insert_one(
        {"_id": "policy_config", "require_donor_verification": True, "updated_at": now}
    )
    db[USERS_COLLECTION].insert_one(
        {
            "_id": "usr_e2e_admin",
            "email": "e2e-admin@example.org",
            "password_hash": hash_password("AdminPass123!"),
            "full_name": "E2E Admin",
            "phone": "+91-9800000000",
            "role": UserRole.ADMIN.value,
            "profile_id": None,
            "is_active": True,
            "last_login_at": None,
            "created_at": now,
            "updated_at": now,
        }
    )

    app = create_app()
    with TestClient(app) as tc:
        yield tc, db, {"Authorization": f"Bearer {create_access_token('usr_e2e_admin', 'ADMIN')}"}

    client.drop_database(E2E_DB_NAME)
    reset_client()
    client.close()


def _fake_freezing_weather(*args, **kwargs) -> CurrentWeatherResponse:
    now = datetime.now(timezone.utc)
    return CurrentWeatherResponse(
        coordinates=Coordinates(latitude=28.68, longitude=77.22),
        current=CurrentWeatherData(
            temperature_c=2.5,
            feels_like_c=0.5,
            humidity_pct=78.0,
            wind_kph=14.0,
            observed_at=now,
            condition="Cold mist",
        ),
        metadata=WeatherMetadata(
            source="open_meteo",
            data_type="current",
            fetched_at=now,
            is_stale=False,
            is_fallback=False,
        ),
    )


def test_full_4_module_golden_and_discrepancy_journey(e2e_client):
    tc, db, admin_headers = e2e_client

    # 1. Member 1: Register & login Donor + Shelter
    d_reg = tc.post(
        "/api/v1/auth/register",
        json={
            "email": "e2e-donor@example.org",
            "password": "StrongPassword123!",
            "full_name": "E2E Donor",
            "phone": "+91-9800000001",
            "role": "DONOR",
            "donor_profile": {
                "display_name": "Warm Hearts E2E",
                "donor_type": "ORGANIZATION",
                "contact_phone": "+91-9800000001",
                "city": "New Delhi",
            },
        },
    )
    assert d_reg.status_code == 201, d_reg.text
    donor_id = d_reg.json()["profile_id"]
    donor_token = tc.post(
        "/api/v1/auth/login",
        json={"email": "e2e-donor@example.org", "password": "StrongPassword123!"},
    ).json()["access_token"]
    donor_headers = {"Authorization": f"Bearer {donor_token}"}

    s_reg = tc.post(
        "/api/v1/auth/register",
        json={
            "email": "e2e-shelter@example.org",
            "password": "StrongPassword123!",
            "full_name": "E2E Shelter",
            "phone": "+91-9811111111",
            "role": "SHELTER",
            "shelter_profile": {
                "organization_name": "Northgate E2E Shelter",
                "registration_number": "NGO-E2E-001",
                "contact_name": "Meera",
                "contact_phone": "+91-9811111111",
                "address_text": "14 Station Road",
                "city": "New Delhi",
                "state": "Delhi",
                "postal_code": "110054",
                "latitude": 28.68,
                "longitude": 77.22,
                "capacity_beds": 120,
            },
        },
    )
    assert s_reg.status_code == 201, s_reg.text
    shelter_id = s_reg.json()["profile_id"]
    shelter_token = tc.post(
        "/api/v1/auth/login",
        json={"email": "e2e-shelter@example.org", "password": "StrongPassword123!"},
    ).json()["access_token"]
    shelter_headers = {"Authorization": f"Bearer {shelter_token}"}

    # Admin verifies Donor & Shelter
    assert tc.post(f"/api/v1/admin/donors/{donor_id}/verify", headers=admin_headers, json={"decision": "APPROVE"}).status_code == 200
    assert tc.post(f"/api/v1/admin/shelters/{shelter_id}/verify", headers=admin_headers, json={"decision": "APPROVE"}).status_code == 200

    # 2. Member 3: Seed latest freezing weather record (2.5°C) then shelter requests 30 blankets -> CRITICAL!
    from app.modules.shelters.models import build_weather_record_document
    from app.modules.shelters.repository import ShelterRepository

    ShelterRepository(db).save_weather_record(
        build_weather_record_document(
            shelter_id=shelter_id,
            city="New Delhi",
            temperature_c=3.0,
            feels_like_c=1.0,
            min_forecast_temp_c=2.5,
            humidity_pct=78.0,
            wind_kph=14.0,
            source="open_meteo",
        )
    )
    req_resp = tc.post(
        "/api/v1/requirements",
        headers=shelter_headers,
        json={"category": "blanket", "quantity_needed": 30, "notes": "Freezing night"},
    )
    assert req_resp.status_code == 201, req_resp.text
    req_data = req_resp.json()["data"]
    req_id = req_data["id"]
    assert req_data["urgency_level"] == "critical"
    assert req_data["is_cold_night_triggered"] is True

    # Donor sees shelter on Priority Feed!
    feed = tc.get("/api/v1/shelters/priority", headers=donor_headers)
    assert feed.status_code == 200, feed.text
    assert feed.json()["data"]["items"][0]["shelter_id"] == shelter_id

    # 3. Member 2 + Member 4: Create Collection Point & Lot (writes REAL Ledger entry #1!)
    cp = tc.post(
        "/api/v1/collection-points",
        headers=donor_headers,
        json={
            "name": "Block B",
            "address_text": "Campus Gate 2",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110016",
            "contact_phone": "+91-9800000001",
        },
    ).json()
    lot_resp = tc.post(
        "/api/v1/inventory/lots",
        headers={**donor_headers, "Idempotency-Key": str(uuid4())},
        json={
            "collection_point_id": cp["id"],
            "item_type": "BLANKET",
            "condition": "NEW",
            "quantity": 50,
        },
    )
    assert lot_resp.status_code == 201, lot_resp.text
    lot_id = lot_resp.json()["id"]
    assert lot_resp.json()["ledger_entry_number"] == 1

    # 4. Member 2 + M3 + M4: Reserve 18 blankets referencing Member 3's requirement!
    res_resp = tc.post(
        "/api/v1/reservations",
        headers={**donor_headers, "Idempotency-Key": str(uuid4())},
        json={
            "lot_id": lot_id,
            "shelter_id": shelter_id,
            "shelter_request_id": req_id,
            "quantity": 18,
        },
    )
    assert res_resp.status_code == 201, res_resp.text
    res_id = res_resp.json()["id"]

    # 5. Member 3 + Member 2: Closing requirement MUST be blocked (409) by real ReservationCheckAdapter!
    blocked_close = tc.delete(f"/api/v1/requirements/{req_id}", headers=shelter_headers)
    assert blocked_close.status_code == 409, blocked_close.text

    # 6. Member 4 + Member 2: Partial dispatch 15 of 18 -> 3 return to Available!
    disp = tc.post(
        "/api/v1/handovers/dispatch",
        headers={**donor_headers, "Idempotency-Key": str(uuid4())},
        json={"reservation_id": res_id, "dispatched_qty": 15},
    )
    assert disp.status_code == 201, disp.text
    hnd_id = disp.json()["handover_id"]
    assert disp.json()["released_to_available_qty"] == 3

    # 7. OTP + Shelter blind count = 13 (zero inventory movement!) + Donor agrees (shortfall)
    otp_code = tc.post(
        f"/api/v1/handovers/{hnd_id}/otp",
        headers={**donor_headers, "Idempotency-Key": str(uuid4())},
        json={},
    ).json()["otp_code"]
    cnt = tc.post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        headers={**shelter_headers, "Idempotency-Key": str(uuid4())},
        json={"otp_code": otp_code, "received_qty": 13, "note": "2 missing from sack"},
    )
    assert cnt.status_code == 200, cnt.text
    assert cnt.json()["inventory_moved"] is False

    ack = tc.post(
        f"/api/v1/handovers/{hnd_id}/acknowledge",
        headers={**donor_headers, "Idempotency-Key": str(uuid4())},
        json={"decision": "AGREE", "note": "Accepted shortfall"},
    )
    assert ack.status_code == 200, ack.text
    assert ack.json()["status"] == "CONFIRMED_WITH_SHORTFALL"
    inv_id = ack.json()["investigation_id"]

    # 8. Admin claims & resolves investigation (1 found, 1 lost, >= 20 char evidence)
    assert tc.post(f"/api/v1/investigations/{inv_id}/claim", headers=admin_headers).status_code == 200
    resolved = tc.post(
        f"/api/v1/investigations/{inv_id}/resolve",
        headers={**admin_headers, "Idempotency-Key": str(uuid4())},
        json={
            "found_at_shelter_qty": 1,
            "returned_to_donor_qty": 0,
            "confirmed_lost_qty": 1,
            "evidence_note": "Shelter found 1 blanket in lobby storage; 1 damaged and lost in transit.",
        },
    )
    assert resolved.status_code == 200, resolved.text

    # Verify exact conservation invariant on final lot!
    final_lot = tc.get(f"/api/v1/inventory/lots/{lot_id}", headers=admin_headers).json()
    assert final_lot["is_balanced"] is True
    assert final_lot["available_qty"] == 35
    assert final_lot["reserved_qty"] == 0
    assert final_lot["in_transit_qty"] == 0
    assert final_lot["delivered_qty"] == 14
    assert final_lot["unaccounted_qty"] == 0
    assert final_lot["lost_qty"] == 1

    # 9. Verify REAL SHA-256 Honest Ledger hash chain + Reconciliation!
    chain = tc.get("/api/v1/ledger/verify-chain", headers=admin_headers)
    assert chain.status_code == 200, chain.text
    assert chain.json()["valid"] is True
    assert chain.json()["entries_checked"] >= 6

    recon = tc.post("/api/v1/admin/reconciliation/run", headers=admin_headers)
    assert recon.status_code == 200, recon.text
    assert recon.json()["status"] == "HEALTHY"
    assert recon.json()["discrepancies"] == []
