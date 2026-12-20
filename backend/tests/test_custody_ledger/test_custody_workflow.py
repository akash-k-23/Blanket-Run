"""Comprehensive API, workflow, concurrency, tamper & job tests for Member 4.

Covers test matrix IDs from architecture/12_TESTING_STRATEGY.md:
CUS-01 .. CUS-18 and LDG-01 .. LDG-05.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from app.jobs.reconciliation import run_reconciliation_job
from app.jobs.sla_monitor import run_sla_monitor_job
from app.modules.custody_ledger.constants import (
    DiscrepancyCode,
    HANDOVERS_COLLECTION,
    INVENTORY_LOTS_COLLECTION,
    LEDGER_ENTRIES_COLLECTION,
    LedgerEventType,
    OTP_RECORDS_COLLECTION,
)
from app.modules.custody_ledger.ledger import verify_hash_chain
from app.modules.custody_ledger.repository import LedgerRepository
from app.modules.custody_ledger.service import LedgerService
from handlers.reconciliation_handler import handler as reconciliation_lambda_handler
from handlers.sla_monitor_handler import handler as sla_lambda_handler


def _dispatch(client, dispatched_qty=15, key="disp-1"):
    return client.as_actor("donor").post(
        "/api/v1/handovers/dispatch",
        json={"reservation_id": "res_001", "dispatched_qty": dispatched_qty},
        headers={"Idempotency-Key": key},
    )


def _gen_otp(client, handover_id, key="otp-1"):
    return client.as_actor("donor").post(
        f"/api/v1/handovers/{handover_id}/otp",
        json={},
        headers={"Idempotency-Key": key},
    )


def _lot(client):
    return client.db[INVENTORY_LOTS_COLLECTION].find_one({"_id": "lot_001"})


def test_cus01_partial_dispatch_releases_undispatched_and_logs_two_entries(api_client_factory):
    client = api_client_factory
    res = _dispatch(client, dispatched_qty=15, key="disp-partial")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "IN_TRANSIT"
    assert body["dispatched_qty"] == 15
    assert body["released_to_available_qty"] == 3
    assert len(body["ledger_entry_numbers"]) == 2

    lot = _lot(client)
    assert lot["reserved_qty"] == 0
    assert lot["in_transit_qty"] == 15
    assert lot["available_qty"] == 35  # 32 + 3 released

    # Duplicate dispatch replay returns same handover without moving stock twice
    replay = _dispatch(client, dispatched_qty=15, key="disp-partial")
    assert replay.status_code == 201
    assert replay.json()["handover_id"] == body["handover_id"]
    assert _lot(client)["in_transit_qty"] == 15

    # Different payload with same idempotency key -> 409 IDEMPOTENCY_CONFLICT
    conflict = _dispatch(client, dispatched_qty=12, key="disp-partial")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    # Reconciliation should be 100% HEALTHY
    rec = run_reconciliation_job(db=client.db, clock=client.clock)
    assert rec["status"] == "HEALTHY", rec


def test_cus02_otp_shown_once_and_never_stored_plaintext(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client).json()["handover_id"]
    otp_res = _gen_otp(client, hnd_id, key="otp-once")
    assert otp_res.status_code == 201
    otp_code = otp_res.json()["otp_code"]
    assert len(otp_code) == 6 and otp_code.isdigit()

    # Retrying with same key never re-exposes plaintext OTP
    retry = _gen_otp(client, hnd_id, key="otp-once")
    assert retry.status_code == 409
    assert retry.json()["error"]["code"] == "OTP_ALREADY_ISSUED_USE_NEW_KEY"

    # Plaintext OTP must never appear in otp_records or ledger_entries
    otp_doc = client.db[OTP_RECORDS_COLLECTION].find_one({"handover_id": hnd_id})
    assert otp_code not in str(otp_doc)
    ledger_docs = list(client.db[LEDGER_ENTRIES_COLLECTION].find({}))
    assert all(otp_code not in str(d) for d in ledger_docs)


def test_cus03_invalid_payload_does_not_consume_otp_attempts(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client).json()["handover_id"]
    otp_code = _gen_otp(client, hnd_id).json()["otp_code"]

    bad = client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": otp_code, "received_qty": -1},
        headers={"Idempotency-Key": "cnt-bad"},
    )
    assert bad.status_code == 422

    otp_doc = client.db[OTP_RECORDS_COLLECTION].find_one({"handover_id": hnd_id})
    assert otp_doc["status"] == "ACTIVE"
    assert otp_doc["failed_attempts"] == 0


def test_cus04_expired_otp_rejected_and_regeneration_cap_enforced(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client).json()["handover_id"]
    otp_code = _gen_otp(client, hnd_id, key="otp-gen-0").json()["otp_code"]

    client.clock.advance(minutes=15, seconds=1)
    expired = client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": otp_code, "received_qty": 15},
        headers={"Idempotency-Key": "cnt-exp"},
    )
    assert expired.status_code == 410
    assert expired.json()["error"]["code"] == "OTP_EXPIRED"

    # Regenerate up to max 5 times
    for i in range(1, 6):
        regen = _gen_otp(client, hnd_id, key=f"otp-gen-{i}")
        assert regen.status_code == 201, regen.text
        assert regen.json()["regeneration_count"] == i

    capped = _gen_otp(client, hnd_id, key="otp-gen-6")
    assert capped.status_code == 409
    assert capped.json()["error"]["code"] == "MAX_OTP_REGENERATIONS_REACHED"


def test_cus05_five_wrong_otps_lock_and_require_admin_unlock(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client).json()["handover_id"]
    real_otp = _gen_otp(client, hnd_id).json()["otp_code"]
    wrong_otp = "000000" if real_otp != "000000" else "999999"

    for attempt in range(1, 5):
        res = client.as_actor("shelter").post(
            f"/api/v1/handovers/{hnd_id}/shelter-count",
            json={"otp_code": wrong_otp, "received_qty": 15},
            headers={"Idempotency-Key": f"wrong-{attempt}"},
        )
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "OTP_INVALID"
        assert res.json()["error"]["details"]["attempts_remaining"] == 5 - attempt

    # 5th attempt locks
    fifth = client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": wrong_otp, "received_qty": 15},
        headers={"Idempotency-Key": "wrong-5"},
    )
    assert fifth.status_code == 423
    assert fifth.json()["error"]["code"] == "OTP_LOCKED"

    # OTP_LOCKED event recorded without leaking plaintext OTP
    lock_entries = list(
        client.db[LEDGER_ENTRIES_COLLECTION].find({"event_type": LedgerEventType.OTP_LOCKED.value})
    )
    assert len(lock_entries) == 1
    assert real_otp not in str(lock_entries[0])

    # Donor blocked from regenerating until Admin unlocks
    blocked = _gen_otp(client, hnd_id, key="otp-after-lock")
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "OTP_LOCKED_REQUIRES_ADMIN"

    # Admin unlocks
    unlock = client.as_actor("admin").post(
        f"/api/v1/admin/handovers/{hnd_id}/unlock-otp",
        json={"reason": "Verified shelter phone off-band"},
    )
    assert unlock.status_code == 200

    # Donor can now regenerate
    fresh = _gen_otp(client, hnd_id, key="otp-after-unlock")
    assert fresh.status_code == 201


def test_cus06_concurrent_wrong_otp_attempts_never_exceed_five(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client).json()["handover_id"]
    real_otp = _gen_otp(client, hnd_id).json()["otp_code"]
    wrong_otp = "111111" if real_otp != "111111" else "222222"

    def attempt_once(idx: int) -> int:
        from app.modules.custody_ledger.errors import OtpInvalidError, OtpLockedError
        from app.modules.custody_ledger.repository import CustodyRepository, LedgerRepository
        from app.modules.custody_ledger.service import CustodyService, LedgerService
        from app.modules.custody_ledger.stubs import DirectDbInventoryAdapter
        from tests.test_custody_ledger.conftest import TEST_OTP_PEPPER

        svc = CustodyService(
            repo=CustodyRepository(client.db),
            ledger_service=LedgerService(LedgerRepository(client.db), clock=client.clock),
            inventory_service=DirectDbInventoryAdapter(client.db),
            otp_pepper=TEST_OTP_PEPPER,
            clock=client.clock,
        )
        try:
            svc.submit_shelter_count(
                client.actors["shelter"],
                handover_id=hnd_id,
                otp_code=wrong_otp,
                received_qty=15,
                note=None,
                idempotency_key=f"race-wrong-{idx}",
            )
            return 200
        except OtpInvalidError:
            return 400
        except OtpLockedError:
            return 423

    with ThreadPoolExecutor(max_workers=10) as pool:
        codes = list(pool.map(attempt_once, range(10)))

    otp_doc = client.db[OTP_RECORDS_COLLECTION].find_one({"handover_id": hnd_id})
    assert otp_doc["status"] == "LOCKED"
    assert otp_doc["failed_attempts"] == 5
    assert 423 in codes
    lock_events = list(
        client.db[LEDGER_ENTRIES_COLLECTION].find({"event_type": LedgerEventType.OTP_LOCKED.value})
    )
    assert len(lock_events) == 1


def test_cus07_cus08_perfect_match_zero_movement_on_shelter_count(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client, dispatched_qty=15).json()["handover_id"]
    otp_code = _gen_otp(client, hnd_id).json()["otp_code"]

    cnt = client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": otp_code, "received_qty": 15, "note": "All intact"},
        headers={"Idempotency-Key": "cnt-match"},
    )
    assert cnt.status_code == 200
    assert cnt.json()["status"] == "AWAITING_DONOR_ACK"
    assert cnt.json()["inventory_moved"] is False
    # ZERO inventory movement!
    assert _lot(client)["in_transit_qty"] == 15
    assert _lot(client)["delivered_qty"] == 0

    ack = client.as_actor("donor").post(
        f"/api/v1/handovers/{hnd_id}/acknowledge",
        json={"decision": "AGREE"},
        headers={"Idempotency-Key": "ack-match"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "CONFIRMED"
    assert ack.json()["confirmed_delivered_qty"] == 15
    assert _lot(client)["in_transit_qty"] == 0
    assert _lot(client)["delivered_qty"] == 15

    # CUS-14: duplicate acknowledge never double-moves inventory
    ack_dup = client.as_actor("donor").post(
        f"/api/v1/handovers/{hnd_id}/acknowledge",
        json={"decision": "AGREE"},
        headers={"Idempotency-Key": "ack-match"},
    )
    assert ack_dup.status_code == 200
    assert _lot(client)["delivered_qty"] == 15

    assert run_reconciliation_job(db=client.db, clock=client.clock)["status"] == "HEALTHY"


def test_cus09_cus15_cus16_agreed_shortfall_and_investigation_resolution(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client, dispatched_qty=15).json()["handover_id"]
    otp_code = _gen_otp(client, hnd_id).json()["otp_code"]

    client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": otp_code, "received_qty": 13, "note": "2 missing"},
        headers={"Idempotency-Key": "cnt-short"},
    )
    ack = client.as_actor("donor").post(
        f"/api/v1/handovers/{hnd_id}/acknowledge",
        json={"decision": "AGREE", "note": "Accepted shortfall"},
        headers={"Idempotency-Key": "ack-short"},
    )
    assert ack.status_code == 200
    body = ack.json()
    assert body["status"] == "CONFIRMED_WITH_SHORTFALL"
    assert body["confirmed_delivered_qty"] == 13
    assert body["unaccounted_qty"] == 2
    inv_id = body["investigation_id"]
    assert inv_id is not None

    lot = _lot(client)
    assert lot["delivered_qty"] == 13
    assert lot["unaccounted_qty"] == 2
    assert lot["in_transit_qty"] == 0

    # Claim as admin
    claim = client.as_actor("admin").post(f"/api/v1/investigations/{inv_id}/claim")
    assert claim.status_code == 200

    # Admin2 cannot resolve case claimed by Admin1
    wrong_admin = client.as_actor("admin2").post(
        f"/api/v1/investigations/{inv_id}/resolve",
        json={
            "found_at_shelter_qty": 1,
            "returned_to_donor_qty": 0,
            "confirmed_lost_qty": 1,
            "evidence_note": "Valid evidence note exceeding twenty characters.",
        },
        headers={"Idempotency-Key": "inv-res-wrong"},
    )
    assert wrong_admin.status_code == 409
    assert wrong_admin.json()["error"]["code"] == "NOT_CLAIMED_BY_YOU"

    # CUS-15: evidence < 20 chars -> 422
    short_ev = client.as_actor("admin").post(
        f"/api/v1/investigations/{inv_id}/resolve",
        json={
            "found_at_shelter_qty": 1,
            "returned_to_donor_qty": 0,
            "confirmed_lost_qty": 1,
            "evidence_note": "Too short note",
        },
        headers={"Idempotency-Key": "inv-res-short"},
    )
    assert short_ev.status_code == 422

    # CUS-16: bad split sum -> 409 INVALID_SPLIT_SUM
    bad_sum = client.as_actor("admin").post(
        f"/api/v1/investigations/{inv_id}/resolve",
        json={
            "found_at_shelter_qty": 1,
            "returned_to_donor_qty": 1,
            "confirmed_lost_qty": 1,
            "evidence_note": "Detailed evidence confirming quantities checked with shelter.",
        },
        headers={"Idempotency-Key": "inv-res-badsum"},
    )
    assert bad_sum.status_code == 409
    assert bad_sum.json()["error"]["code"] == "INVALID_SPLIT_SUM"

    # Valid resolution: 1 found + 1 lost = 2
    ok = client.as_actor("admin").post(
        f"/api/v1/investigations/{inv_id}/resolve",
        json={
            "found_at_shelter_qty": 1,
            "returned_to_donor_qty": 0,
            "confirmed_lost_qty": 1,
            "evidence_note": "Shelter found 1 blanket in lobby storeroom; 1 torn blanket discarded.",
        },
        headers={"Idempotency-Key": "inv-res-ok"},
    )
    assert ok.status_code == 200
    final_lot = _lot(client)
    assert final_lot["delivered_qty"] == 14
    assert final_lot["unaccounted_qty"] == 0
    assert final_lot["lost_qty"] == 1
    assert (
        final_lot["available_qty"]
        + final_lot["reserved_qty"]
        + final_lot["in_transit_qty"]
        + final_lot["delivered_qty"]
        + final_lot["unaccounted_qty"]
        + final_lot["withdrawn_qty"]
        + final_lot["lost_qty"]
        == 50
    )
    assert run_reconciliation_job(db=client.db, clock=client.clock)["status"] == "HEALTHY"


def test_cus10_zero_received_agreed(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client, dispatched_qty=10).json()["handover_id"]
    otp_code = _gen_otp(client, hnd_id).json()["otp_code"]

    client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": otp_code, "received_qty": 0, "note": "Nothing arrived"},
        headers={"Idempotency-Key": "cnt-zero"},
    )
    ack = client.as_actor("donor").post(
        f"/api/v1/handovers/{hnd_id}/acknowledge",
        json={"decision": "AGREE"},
        headers={"Idempotency-Key": "ack-zero"},
    )
    assert ack.status_code == 200
    assert ack.json()["unaccounted_qty"] == 10
    assert ack.json()["confirmed_delivered_qty"] == 0
    assert _lot(client)["unaccounted_qty"] == 10
    assert _lot(client)["in_transit_qty"] == 0


def test_cus11_cus12_cus17_disputed_lost_passes_through_unaccounted(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client, dispatched_qty=10).json()["handover_id"]
    otp_code = _gen_otp(client, hnd_id).json()["otp_code"]

    client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": otp_code, "received_qty": 0, "note": "Truck never arrived"},
        headers={"Idempotency-Key": "cnt-dzero"},
    )
    ack = client.as_actor("donor").post(
        f"/api/v1/handovers/{hnd_id}/acknowledge",
        json={"decision": "DISPUTE", "note": "Driver confirmed drop-off outside gate"},
        headers={"Idempotency-Key": "ack-dzero"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "DISPUTED"
    assert ack.json()["dispute_reason"] == "DISPUTED_ZERO_RECEIVED"
    # Frozen in in_transit!
    assert _lot(client)["in_transit_qty"] == 10
    inv_id = ack.json()["investigation_id"]

    client.as_actor("admin").post(f"/api/v1/investigations/{inv_id}/claim")
    resolved = client.as_actor("admin").post(
        f"/api/v1/investigations/{inv_id}/resolve",
        json={
            "found_at_shelter_qty": 6,
            "returned_to_donor_qty": 2,
            "confirmed_lost_qty": 2,
            "evidence_note": "Verified CCTV: 6 delivered, 2 returned, 2 missing from sack.",
        },
        headers={"Idempotency-Key": "res-disputed-lost"},
    )
    assert resolved.status_code == 200
    # ADR-008: MUST produce 2 chained ledger entries (SHORTFALL_RECORDED then DISCREPANCY_RESOLVED)!
    nums = resolved.json()["ledger_entry_numbers"]
    assert len(nums) == 2
    e_stage = client.db[LEDGER_ENTRIES_COLLECTION].find_one({"entry_number": nums[0]})
    e_final = client.db[LEDGER_ENTRIES_COLLECTION].find_one({"entry_number": nums[1]})
    assert e_stage["event_type"] == LedgerEventType.SHORTFALL_RECORDED.value
    assert e_stage["qty_deltas"] == {"in_transit": -2, "unaccounted": 2}
    assert e_final["event_type"] == LedgerEventType.DISCREPANCY_RESOLVED.value
    assert e_final["qty_deltas"]["unaccounted"] == -2
    assert e_final["qty_deltas"]["lost"] == 2

    lot = _lot(client)
    assert lot["in_transit_qty"] == 0
    assert lot["unaccounted_qty"] == 0
    assert lot["delivered_qty"] == 6
    assert lot["lost_qty"] == 2
    assert lot["available_qty"] == 42  # 32 + 8 released + 2 returned
    assert run_reconciliation_job(db=client.db, clock=client.clock)["status"] == "HEALTHY"


def test_cus13_over_receipt_auto_disputes_and_blocks_donor_agree(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client, dispatched_qty=15).json()["handover_id"]
    otp_code = _gen_otp(client, hnd_id).json()["otp_code"]

    over = client.as_actor("shelter").post(
        f"/api/v1/handovers/{hnd_id}/shelter-count",
        json={"otp_code": otp_code, "received_qty": 18, "note": "Counted 18 blankets"},
        headers={"Idempotency-Key": "cnt-over"},
    )
    assert over.status_code == 200
    assert over.json()["status"] == "DISPUTED"
    assert over.json()["dispute_reason"] == "OVER_RECEIPT"
    assert over.json()["inventory_moved"] is False
    assert over.json()["investigation_id"] is not None
    assert _lot(client)["in_transit_qty"] == 15

    # Donor AGREE blocked!
    blocked = client.as_actor("donor").post(
        f"/api/v1/handovers/{hnd_id}/acknowledge",
        json={"decision": "AGREE"},
        headers={"Idempotency-Key": "ack-over"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "OVER_RECEIPT_REQUIRES_ADMIN"


def test_cus18_sla_monitor_flags_overdue_without_auto_confirming(api_client_factory):
    client = api_client_factory
    hnd_id = _dispatch(client, dispatched_qty=15).json()["handover_id"]

    # Advance 24h01m past dispatch
    client.clock.advance(hours=24, minutes=1)
    report = run_sla_monitor_job(db=client.db, clock=client.clock)
    assert hnd_id in report["shelter_newly_flagged"]
    assert report["auto_confirmed_count"] == 0

    hnd = client.db[HANDOVERS_COLLECTION].find_one({"_id": hnd_id})
    assert hnd["status"] == "IN_TRANSIT"  # NEVER auto-confirmed!
    assert hnd["sla_shelter_overdue_notified_at"] is not None
    assert _lot(client)["in_transit_qty"] == 15

    # Also verify Lambda handler wrapper runs cleanly
    lambda_res = sla_lambda_handler({}, None, db=client.db)
    assert lambda_res["statusCode"] == 200

    # Admin SLA endpoint returns the overdue handover
    api_sla = client.as_actor("admin").get("/api/v1/admin/sla-overdue")
    assert api_sla.status_code == 200
    assert len(api_sla.json()["shelter_count_overdue"]) == 1


def test_ldg01_to_ldg04_tamper_detection_never_auto_repairs(api_client_factory):
    client = api_client_factory
    _dispatch(client, dispatched_qty=15)

    # LDG-01: valid hash chain via API
    verify_ok = client.as_actor("admin").get("/api/v1/ledger/verify-chain")
    assert verify_ok.status_code == 200
    assert verify_ok.json()["valid"] is True

    # LDG-03: tamper lot counter directly in DB -> reconciliation reports mismatch & does NOT repair!
    client.db[INVENTORY_LOTS_COLLECTION].update_one(
        {"_id": "lot_001"}, {"$set": {"available_qty": 99}}
    )
    rec_res = reconciliation_lambda_handler({}, None, db=client.db)
    assert rec_res["statusCode"] == 200
    report = rec_res["body"]
    assert report["status"] == "MISMATCH_FOUND"
    codes = {d["code"] for d in report["discrepancies"]}
    assert DiscrepancyCode.LOT_BALANCE_MISMATCH.value in codes
    assert DiscrepancyCode.LEDGER_SNAPSHOT_DRIFT.value in codes
    # Verify NO auto-repair occurred!
    assert _lot(client)["available_qty"] == 99

    # LDG-02: tamper ledger metadata directly in DB -> verify-chain catches exact entry
    client.db[LEDGER_ENTRIES_COLLECTION].update_one(
        {"entry_number": 2}, {"$set": {"metadata": {"tampered": True}}}
    )
    verify_bad = client.as_actor("admin").get("/api/v1/ledger/verify-chain")
    assert verify_bad.status_code == 200
    assert verify_bad.json()["valid"] is False
    assert verify_bad.json()["broken_at_entry"] == 2

    # LDG-04: delete entry #3 directly -> detects gap
    client.db[LEDGER_ENTRIES_COLLECTION].delete_one({"entry_number": 3})
    all_entries = list(client.db[LEDGER_ENTRIES_COLLECTION].find({}).sort("entry_number", 1))
    gap_res = verify_hash_chain(all_entries)
    assert gap_res["valid"] is False
    assert any(d["code"] == DiscrepancyCode.LEDGER_SEQUENCE_GAP.value for d in gap_res["discrepancies"])


def test_ldg05_concurrent_ledger_appends_are_strictly_monotonic(fake_db, clock):
    repo = LedgerRepository(fake_db)
    svc = LedgerService(repo, clock=clock)

    def append_one(i: int):
        return svc.append_event(
            None,
            event_type=LedgerEventType.URGENCY_CHANGED.value,
            actor_user_id="SYSTEM_WEATHER",
            actor_role="SYSTEM",
            shelter_id="shl_001",
            qty_deltas={},
            metadata={"idx": i},
        )

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(append_one, range(10)))

    nums = sorted(r["entry_number"] for r in results)
    assert nums == list(range(1, 11))
    assert svc.verify_chain()["valid"] is True


def test_admin_overview_and_rbac_guards(api_client_factory):
    client = api_client_factory
    _dispatch(client, dispatched_qty=15)

    # Donor cannot access admin endpoints
    assert client.as_actor("donor").get("/api/v1/ledger/verify-chain").status_code == 403
    assert client.as_actor("donor").get("/api/v1/admin/sla-overdue").status_code == 403
    assert client.as_actor("donor").post("/api/v1/admin/reconciliation/run").status_code == 403
    assert client.as_actor("donor").get("/api/v1/admin/dashboard/overview").status_code == 403

    # Other donor cannot view someone else's handover
    hnd_id = client.db[HANDOVERS_COLLECTION].find_one({})["_id"]
    assert client.as_actor("other_donor").get(f"/api/v1/handovers/{hnd_id}").status_code == 403

    # Admin overview returns aggregated summary
    ov = client.as_actor("admin").get("/api/v1/admin/dashboard/overview")
    assert ov.status_code == 200
    body = ov.json()
    assert body["inventory_totals"]["total_registered_qty"] == 50
    assert body["inventory_totals"]["in_transit_qty"] == 15
    assert body["shelter_alerts"]["critical_weather_shelters"] == 1
