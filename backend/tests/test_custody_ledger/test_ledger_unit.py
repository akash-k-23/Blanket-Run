"""Unit tests for Honest Ledger canonical SHA-256 hash chaining & tamper detection."""

from __future__ import annotations

from app.modules.custody_ledger.constants import DiscrepancyCode, GENESIS_PREV_HASH
from app.modules.custody_ledger.ledger import (
    compute_entry_hash,
    sanitize_ledger_metadata,
    verify_hash_chain,
)


def _make_entry(num: int, prev_hash: str, metadata: dict | None = None) -> dict:
    entry = {
        "_id": f"ldg_{num}",
        "entry_number": num,
        "prev_hash": prev_hash,
        "hash_version": "v1",
        "event_type": "STOCK_RESERVED",
        "actor_user_id": "usr_1",
        "actor_role": "DONOR",
        "lot_id": "lot_1",
        "shelter_id": "shl_1",
        "donor_id": "dnr_1",
        "reservation_id": "res_1",
        "handover_id": None,
        "investigation_id": None,
        "qty_deltas": {"available": -5, "reserved": 5},
        "metadata": metadata or {"note": "ok"},
        "occurred_at": f"2026-12-20T04:00:0{num}.123Z",
    }
    entry["entry_hash"] = compute_entry_hash(entry)
    return entry


def test_canonical_hash_is_deterministic_across_key_order():
    e1 = _make_entry(1, GENESIS_PREV_HASH, {"a": 1, "b": 2})
    e2 = _make_entry(1, GENESIS_PREV_HASH, {"b": 2, "a": 1})
    assert e1["entry_hash"] == e2["entry_hash"]


def test_verify_valid_chain():
    e1 = _make_entry(1, GENESIS_PREV_HASH)
    e2 = _make_entry(2, e1["entry_hash"])
    e3 = _make_entry(3, e2["entry_hash"])
    result = verify_hash_chain([e1, e2, e3])
    assert result["valid"] is True
    assert result["entries_checked"] == 3
    assert result["latest_entry_number"] == 3
    assert result["broken_at_entry"] is None


def test_verify_detects_one_byte_metadata_tamper():
    e1 = _make_entry(1, GENESIS_PREV_HASH)
    e2 = _make_entry(2, e1["entry_hash"], {"note": "clean"})
    e3 = _make_entry(3, e2["entry_hash"])
    e2["metadata"]["note"] = "cleaN"  # 1-byte tamper
    result = verify_hash_chain([e1, e2, e3])
    assert result["valid"] is False
    assert result["broken_at_entry"] == 2
    assert any(d["code"] == DiscrepancyCode.LEDGER_HASH_TAMPERED.value for d in result["discrepancies"])


def test_verify_detects_deleted_middle_entry():
    e1 = _make_entry(1, GENESIS_PREV_HASH)
    e2 = _make_entry(2, e1["entry_hash"])
    e3 = _make_entry(3, e2["entry_hash"])
    result = verify_hash_chain([e1, e3])
    assert result["valid"] is False
    assert result["broken_at_entry"] == 2
    codes = {d["code"] for d in result["discrepancies"]}
    assert DiscrepancyCode.LEDGER_SEQUENCE_GAP.value in codes
    assert DiscrepancyCode.LEDGER_PREV_HASH_BROKEN.value in codes


def test_sanitize_ledger_metadata_strips_secrets():
    cleaned = sanitize_ledger_metadata(
        {
            "otp_code": "123456",
            "otp_hash": "abc",
            "otp_salt": "xyz",
            "password_hash": "pwh",
            "nested": {"access_token": "jwt", "keep": "safe"},
            "reason": "ok",
        }
    )
    assert cleaned == {"nested": {"keep": "safe"}, "reason": "ok"}
