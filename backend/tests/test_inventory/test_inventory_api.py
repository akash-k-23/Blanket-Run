"""Integration & concurrency tests for Member 2 (INV-01 through INV-10 + IDOR)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient

from app.modules.inventory.constants import is_lot_balanced


def _create_cp(client: TestClient, headers: dict[str, str], name: str = "Block B Storage") -> dict:
    resp = client.post(
        "/api/v1/collection-points",
        headers=headers,
        json={
            "name": name,
            "address_text": "Campus Gate 2, Ring Road",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110016",
            "operating_hours": "10:00-19:00",
            "contact_phone": "+91-9800000001",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_lot(
    client: TestClient,
    headers: dict[str, str],
    cp_id: str,
    *,
    item_type: str = "BLANKET",
    quantity: int = 50,
    idempotency_key: str | None = None,
) -> tuple[int, dict]:
    resp = client.post(
        "/api/v1/inventory/lots",
        headers={**headers, "Idempotency-Key": idempotency_key or str(uuid4())},
        json={
            "collection_point_id": cp_id,
            "item_type": item_type,
            "condition": "CLEAN_USED",
            "size_label": "ADULT_FREE",
            "quantity": quantity,
            "description": "Wool blankets",
        },
    )
    return resp.status_code, resp.json()


def test_inv01_register_lot_and_ledger_event(client, seeded_actors, ledger_stub):
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    code, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], quantity=50)
    assert code == 201
    assert lot["total_registered_qty"] == 50
    assert lot["available_qty"] == 50
    assert lot["reserved_qty"] == 0
    assert lot["in_transit_qty"] == 0
    assert lot["delivered_qty"] == 0
    assert lot["unaccounted_qty"] == 0
    assert lot["withdrawn_qty"] == 0
    assert lot["lost_qty"] == 0
    assert lot["is_balanced"] is True
    assert lot["status"] == "OPEN"
    assert lot["ledger_entry_number"] == 1
    assert ledger_stub.events[0]["event_type"] == "LOT_REGISTERED"


def test_inv02_concurrent_reservations_cannot_oversell(app, client, seeded_actors, test_db):
    """Two simultaneous requests reserving 15 each from available=20 -> exactly 1 wins."""
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    _, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], quantity=20)
    lot_id = lot["id"]
    shelter_id = seeded_actors["shelter_verified_id"]
    headers = seeded_actors["donor_a_headers"]

    def _reserve_worker(idx: int) -> tuple[int, dict]:
        with TestClient(app) as local_client:
            resp = local_client.post(
                "/api/v1/reservations",
                headers={**headers, "Idempotency-Key": f"race-key-{idx}-{uuid4()}"},
                json={"lot_id": lot_id, "shelter_id": shelter_id, "quantity": 15},
            )
            return resp.status_code, resp.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_reserve_worker, [1, 2]))

    statuses = sorted(code for code, _ in results)
    assert statuses == [201, 409], f"Expected [201, 409], got {results}"

    conflict_body = next(body for code, body in results if code == 409)
    assert conflict_body["error"]["code"] == "INSUFFICIENT_STOCK"

    lot_doc = test_db["inventory_lots"].find_one({"_id": lot_id})
    assert lot_doc["available_qty"] == 5
    assert lot_doc["reserved_qty"] == 15
    assert is_lot_balanced(lot_doc)


def test_inv03_unverified_shelter_and_unverified_donor_blocked(client, seeded_actors, test_db):
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    _, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], quantity=20)

    # Pending shelter blocked
    resp = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": str(uuid4())},
        json={
            "lot_id": lot["id"],
            "shelter_id": seeded_actors["shelter_pending_id"],
            "quantity": 5,
        },
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "SHELTER_NOT_VERIFIED"

    # Lot untouched
    lot_doc = test_db["inventory_lots"].find_one({"_id": lot["id"]})
    assert lot_doc["available_qty"] == 20
    assert lot_doc["reserved_qty"] == 0

    # Pending donor blocked when require_donor_verification=True
    cp_p = _create_cp(client, seeded_actors["donor_pending_headers"], "Pending Donor CP")
    _, lot_p = _create_lot(client, seeded_actors["donor_pending_headers"], cp_p["id"], quantity=10)
    resp_p = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_pending_headers"], "Idempotency-Key": str(uuid4())},
        json={
            "lot_id": lot_p["id"],
            "shelter_id": seeded_actors["shelter_verified_id"],
            "quantity": 5,
        },
    )
    assert resp_p.status_code == 403
    assert resp_p.json()["error"]["code"] == "DONOR_NOT_VERIFIED"


def test_inv04_inv05_idempotency_replay_and_conflict(client, seeded_actors, ledger_stub, request_stub):
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    _, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], quantity=30)

    key = "fixed-res-idemp-key-001"
    payload = {
        "lot_id": lot["id"],
        "shelter_id": seeded_actors["shelter_verified_id"],
        "shelter_request_id": "req_demo_001",
        "quantity": 10,
    }
    first = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": key},
        json=payload,
    )
    assert first.status_code == 201

    # Same key + same payload replays original reservation without double-deducting
    replay = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": key},
        json=payload,
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == first.json()["id"]
    assert replay.json()["replayed"] is True

    # Only 1 STOCK_RESERVED event and 1 request counter sync!
    reserved_events = [e for e in ledger_stub.events if e["event_type"] == "STOCK_RESERVED"]
    assert len(reserved_events) == 1
    assert len(request_stub.calls) == 1
    assert request_stub.calls[0]["delta_reserved"] == 10

    # Same key + different payload -> 409 IDEMPOTENCY_CONFLICT
    conflict = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": key},
        json={**payload, "quantity": 12},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_inv06_inv07_withdraw_and_insufficient_guard(client, seeded_actors, ledger_stub):
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    _, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], quantity=20)

    # Reserve 12 -> available becomes 8
    r = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": str(uuid4())},
        json={"lot_id": lot["id"], "shelter_id": seeded_actors["shelter_verified_id"], "quantity": 12},
    )
    assert r.status_code == 201

    # Withdraw 10 (exceeds available 8!) -> 409
    bad_w = client.post(
        f"/api/v1/inventory/lots/{lot['id']}/withdraw",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": str(uuid4())},
        json={"quantity": 10, "reason": "Damaged by dampness"},
    )
    assert bad_w.status_code == 409
    assert bad_w.json()["error"]["code"] == "INSUFFICIENT_STOCK"

    # Withdraw 5 (valid) + idempotent replay
    w_key = str(uuid4())
    w1 = client.post(
        f"/api/v1/inventory/lots/{lot['id']}/withdraw",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": w_key},
        json={"quantity": 5, "reason": "Damaged by dampness"},
    )
    assert w1.status_code == 200
    assert w1.json()["available_qty"] == 3
    assert w1.json()["withdrawn_qty"] == 5
    assert w1.json()["is_balanced"] is True

    w2 = client.post(
        f"/api/v1/inventory/lots/{lot['id']}/withdraw",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": w_key},
        json={"quantity": 5, "reason": "Damaged by dampness"},
    )
    assert w2.status_code == 200
    assert w2.json()["replayed"] is True
    assert w2.json()["withdrawn_qty"] == 5
    assert sum(1 for e in ledger_stub.events if e["event_type"] == "STOCK_WITHDRAWN") == 1


def test_inv08_cancel_reservation_and_race_safety(app, client, seeded_actors, ledger_stub, request_stub):
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    _, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], quantity=25)

    r = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": str(uuid4())},
        json={
            "lot_id": lot["id"],
            "shelter_id": seeded_actors["shelter_verified_id"],
            "shelter_request_id": "req_demo_cancel",
            "quantity": 10,
        },
    )
    res_id = r.json()["id"]

    # Concurrent cancel with different idempotency keys -> exactly 1 cancels, 1 gets 409
    def _cancel_worker(idx: int) -> int:
        with TestClient(app) as local_client:
            resp = local_client.post(
                f"/api/v1/reservations/{res_id}/cancel",
                headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": f"cancel-{idx}-{uuid4()}"},
                json={"reason": "Shelter rescheduled"},
            )
            return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(pool.map(_cancel_worker, [1, 2]))

    assert codes == [200, 409]
    lot_after = client.get(f"/api/v1/inventory/lots/{lot['id']}", headers=seeded_actors["donor_a_headers"]).json()
    assert lot_after["available_qty"] == 25
    assert lot_after["reserved_qty"] == 0
    assert lot_after["is_balanced"] is True
    assert sum(1 for e in ledger_stub.events if e["event_type"] == "RESERVATION_RELEASED") == 1
    assert request_stub.calls[-1]["delta_reserved"] == -10


def test_inv09_collection_point_deactivate_guard(client, seeded_actors):
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    _, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], quantity=10)

    r = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": str(uuid4())},
        json={"lot_id": lot["id"], "shelter_id": seeded_actors["shelter_verified_id"], "quantity": 4},
    )
    assert r.status_code == 201

    # Cannot deactivate while reserved_qty > 0
    deact = client.patch(
        f"/api/v1/collection-points/{cp['id']}",
        headers=seeded_actors["donor_a_headers"],
        json={"is_active": False},
    )
    assert deact.status_code == 409
    assert deact.json()["error"]["code"] == "ACTIVE_STOCK_EXISTS"

    # Cancel reservation -> now deactivation succeeds
    c = client.post(
        f"/api/v1/reservations/{r.json()['id']}/cancel",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": str(uuid4())},
        json={"reason": "Closing storage point"},
    )
    assert c.status_code == 200

    deact_ok = client.patch(
        f"/api/v1/collection-points/{cp['id']}",
        headers=seeded_actors["donor_a_headers"],
        json={"is_active": False},
    )
    assert deact_ok.status_code == 200
    assert deact_ok.json()["is_active"] is False


def test_inv10_idor_protection_and_summary(client, seeded_actors):
    cp_a = _create_cp(client, seeded_actors["donor_a_headers"], "Donor A CP")
    _, lot_a = _create_lot(client, seeded_actors["donor_a_headers"], cp_a["id"], quantity=40)

    # Donor B cannot view, withdraw, or reserve from Donor A's lot
    assert client.get(f"/api/v1/inventory/lots/{lot_a['id']}", headers=seeded_actors["donor_b_headers"]).status_code == 403
    assert (
        client.post(
            f"/api/v1/inventory/lots/{lot_a['id']}/withdraw",
            headers={**seeded_actors["donor_b_headers"], "Idempotency-Key": str(uuid4())},
            json={"quantity": 1, "reason": "Unauthorized attempt"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/reservations",
            headers={**seeded_actors["donor_b_headers"], "Idempotency-Key": str(uuid4())},
            json={
                "lot_id": lot_a["id"],
                "shelter_id": seeded_actors["shelter_verified_id"],
                "quantity": 1,
            },
        ).status_code
        == 403
    )

    # Summary checks
    donor_sum = client.get("/api/v1/inventory/summary", headers=seeded_actors["donor_a_headers"])
    assert donor_sum.status_code == 200
    assert donor_sum.json()["scope"] == "DONOR"
    assert donor_sum.json()["total_registered_qty"] == 40
    assert donor_sum.json()["is_balanced"] is True

    admin_sum = client.get("/api/v1/inventory/summary", headers=seeded_actors["admin_headers"])
    assert admin_sum.status_code == 200
    assert admin_sum.json()["scope"] == "GLOBAL"
    assert admin_sum.json()["total_registered_qty"] == 40

    # Missing Idempotency-Key returns 400
    missing_key = client.post(
        "/api/v1/inventory/lots",
        headers=seeded_actors["donor_a_headers"],
        json={
            "collection_point_id": cp_a["id"],
            "item_type": "JACKET",
            "condition": "NEW",
            "quantity": 5,
        },
    )
    assert missing_key.status_code == 400
    assert missing_key.json()["error"]["code"] == "MISSING_IDEMPOTENCY_KEY"


def test_request_item_type_mismatch_rejected(client, seeded_actors, test_db):
    test_db["shelter_requests"].insert_one(
        {
            "_id": "req_jackets_only",
            "shelter_id": seeded_actors["shelter_verified_id"],
            "item_type": "JACKET",
            "requested_qty": 10,
        }
    )
    cp = _create_cp(client, seeded_actors["donor_a_headers"])
    _, lot = _create_lot(client, seeded_actors["donor_a_headers"], cp["id"], item_type="BLANKET", quantity=10)

    resp = client.post(
        "/api/v1/reservations",
        headers={**seeded_actors["donor_a_headers"], "Idempotency-Key": str(uuid4())},
        json={
            "lot_id": lot["id"],
            "shelter_id": seeded_actors["shelter_verified_id"],
            "shelter_request_id": "req_jackets_only",
            "quantity": 5,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "REQUEST_ITEM_TYPE_MISMATCH"
