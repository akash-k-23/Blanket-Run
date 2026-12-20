"""Integration tests for Member 2's concrete `ReservationCheckAdapter` (Member 3 port)."""

from __future__ import annotations

import asyncio
from typing import Protocol, runtime_checkable
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from pymongo.errors import AutoReconnect

from app.modules.inventory.adapters import (
    ReservationCheckAdapter,
    build_reservation_check_adapter,
)
from app.modules.inventory.constants import (
    RESERVATIONS_COLLECTION,
    ReservationStatus,
    utc_now,
)
from app.modules.inventory.dependencies import get_reservation_check_port
from app.modules.inventory.errors import InventoryValidationError
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.service import InventoryService


@runtime_checkable
class Member3ReservationCheckPortMirror(Protocol):
    """Exact mirror of `origin/pradesh:backend/app/modules/shelters/service.py:ReservationCheckPort`."""

    def has_active_reservation(self, requirement_id: str) -> bool: ...


def _create_cp_and_lot(client, headers: dict[str, str], qty: int = 30) -> str:
    cp_resp = client.post(
        "/api/v1/collection-points",
        headers=headers,
        json={
            "name": "Adapter Test CP",
            "address_text": "10 Winter Lane",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110001",
            "contact_phone": "+91-9800000010",
        },
    )
    assert cp_resp.status_code == 201, cp_resp.text
    lot_resp = client.post(
        "/api/v1/inventory/lots",
        headers={**headers, "Idempotency-Key": str(uuid4())},
        json={
            "collection_point_id": cp_resp.json()["id"],
            "item_type": "BLANKET",
            "condition": "NEW",
            "quantity": qty,
        },
    )
    assert lot_resp.status_code == 201, lot_resp.text
    return lot_resp.json()["id"]


def test_adapter_satisfies_member3_protocol_and_index_exists(test_db):
    adapter = build_reservation_check_adapter(test_db)
    assert isinstance(adapter, Member3ReservationCheckPortMirror)

    indexes = test_db[RESERVATIONS_COLLECTION].index_information()
    assert "idx_res_request_status" in indexes
    assert indexes["idx_res_request_status"]["key"] == [
        ("shelter_request_id", 1),
        ("status", 1),
    ]

    # FastAPI dependency helper returns concrete adapter backed by real InventoryService
    real_service = InventoryService(InventoryRepository(test_db))
    dep_adapter = get_reservation_check_port(service=real_service)
    assert isinstance(dep_adapter, ReservationCheckAdapter)
    assert isinstance(dep_adapter, Member3ReservationCheckPortMirror)


def test_adapter_full_lifecycle_against_real_reservations(client, seeded_actors, test_db):
    headers = seeded_actors["donor_a_headers"]
    shelter_id = seeded_actors["shelter_verified_id"]
    lot_id = _create_cp_and_lot(client, headers, qty=30)
    adapter = build_reservation_check_adapter(test_db)

    req_id = "req_m3_integration_001"
    # 1. No reservation exists yet -> False
    assert adapter.has_active_reservation(req_id) is False

    # 2. Reserve stock referencing requirement -> True (and unrelated ID -> False)
    res_resp = client.post(
        "/api/v1/reservations",
        headers={**headers, "Idempotency-Key": str(uuid4())},
        json={
            "lot_id": lot_id,
            "shelter_id": shelter_id,
            "shelter_request_id": req_id,
            "quantity": 10,
        },
    )
    assert res_resp.status_code == 201, res_resp.text
    res_id = res_resp.json()["id"]

    assert adapter.has_active_reservation(req_id) is True
    assert adapter.has_active_reservation(f"  {req_id}  ") is True
    assert adapter.has_active_reservation("req_other_missing") is False

    # 3. Verify exact async call pattern used by Member 3 (`asyncio.to_thread`)
    assert asyncio.run(asyncio.to_thread(adapter.has_active_reservation, req_id)) is True

    # 4. Cancel reservation (ACTIVE -> CANCELLED) -> False
    cancel_resp = client.post(
        f"/api/v1/reservations/{res_id}/cancel",
        headers={**headers, "Idempotency-Key": str(uuid4())},
        json={"reason": "Shelter requirement changed"},
    )
    assert cancel_resp.status_code == 200, cancel_resp.text
    assert adapter.has_active_reservation(req_id) is False


def test_adapter_status_filtering_dispatched_vs_active(test_db):
    adapter = build_reservation_check_adapter(test_db)
    now = utc_now()
    req_id = "req_status_matrix"

    # DISPATCHED reservation alone returns False (strictly matches ACTIVE contract)
    test_db[RESERVATIONS_COLLECTION].insert_one(
        {
            "_id": "res_dispatched_only",
            "lot_id": "lot_1",
            "donor_id": "dnr_a",
            "shelter_id": "shl_verified",
            "shelter_request_id": req_id,
            "item_type": "BLANKET",
            "reserved_qty": 5,
            "dispatched_qty": 5,
            "released_qty": 0,
            "status": ReservationStatus.DISPATCHED.value,
            "idempotency_key": "k-disp-1",
            "created_at": now,
            "updated_at": now,
        }
    )
    assert adapter.has_active_reservation(req_id) is False

    # Adding an ACTIVE reservation for same requirement flips result to True
    test_db[RESERVATIONS_COLLECTION].insert_one(
        {
            "_id": "res_active_second",
            "lot_id": "lot_1",
            "donor_id": "dnr_a",
            "shelter_id": "shl_verified",
            "shelter_request_id": req_id,
            "item_type": "BLANKET",
            "reserved_qty": 4,
            "dispatched_qty": 0,
            "released_qty": 0,
            "status": ReservationStatus.ACTIVE.value,
            "idempotency_key": "k-act-2",
            "created_at": now,
            "updated_at": now,
        }
    )
    assert adapter.has_active_reservation(req_id) is True


@pytest.mark.parametrize("bad_id", ["", "   ", None, 12345])
def test_adapter_rejects_invalid_requirement_id(test_db, bad_id):
    adapter = build_reservation_check_adapter(test_db)
    with pytest.raises(InventoryValidationError) as exc_info:
        adapter.has_active_reservation(bad_id)  # type: ignore[arg-type]
    assert exc_info.value.code == "INVALID_REQUIREMENT_ID"


def test_adapter_propagates_db_failure_for_fail_closed_503():
    failing_repo = MagicMock(spec=InventoryRepository)
    failing_repo.has_active_reservation_for_request.side_effect = AutoReconnect(
        "mongodb connection lost"
    )
    service = InventoryService(repo=failing_repo)
    adapter = ReservationCheckAdapter(inventory_service=service)

    with pytest.raises(AutoReconnect):
        adapter.has_active_reservation("req_any_id")
