"""Canonical SHA-256 hash chaining and tamper detection for the Honest Ledger."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from typing import Any

from app.modules.custody_ledger.constants import (
    DiscrepancyCode,
    FORBIDDEN_METADATA_KEYS,
    GENESIS_PREV_HASH,
    HASH_VERSION,
)


def sanitize_ledger_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Recursively strip any accidental secret/OTP keys from ledger metadata."""
    if not metadata:
        return {}

    def _clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                str(k): _clean(v)
                for k, v in value.items()
                if str(k).lower() not in FORBIDDEN_METADATA_KEYS
            }
        if isinstance(value, list):
            return [_clean(item) for item in value]
        if isinstance(value, tuple):
            return [_clean(item) for item in value]
        if isinstance(value, (str, int, float, bool)) or value is None:
            return value
        return str(value)

    cleaned = _clean(metadata)
    return cleaned if isinstance(cleaned, dict) else {}


def normalize_qty_deltas(qty_deltas: dict[str, int] | None) -> dict[str, int]:
    """Normalize and sort integer quantity deltas for canonical hashing."""
    if not qty_deltas:
        return {}
    return {str(k): int(v) for k, v in sorted(qty_deltas.items())}


def build_canonical_payload(entry: dict[str, Any]) -> dict[str, Any]:
    """Construct the exact canonical payload hashed under hash_version='v1'."""
    return {
        "hash_version": entry.get("hash_version", HASH_VERSION),
        "entry_number": int(entry["entry_number"]),
        "prev_hash": str(entry["prev_hash"]),
        "event_type": str(entry["event_type"]),
        "actor_user_id": str(entry["actor_user_id"]),
        "actor_role": str(entry["actor_role"]),
        "lot_id": entry.get("lot_id"),
        "shelter_id": entry.get("shelter_id"),
        "donor_id": entry.get("donor_id"),
        "reservation_id": entry.get("reservation_id"),
        "handover_id": entry.get("handover_id"),
        "investigation_id": entry.get("investigation_id"),
        "qty_deltas": normalize_qty_deltas(entry.get("qty_deltas")),
        "metadata": entry.get("metadata") or {},
        "occurred_at": str(entry["occurred_at"]),
    }


def compute_entry_hash(entry: dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest for a ledger entry."""
    canonical_payload = build_canonical_payload(entry)
    encoded = json.dumps(
        canonical_payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def verify_hash_chain(entries: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Verify full continuity, linkage, and SHA-256 integrity of ordered ledger entries.

    Expects entries sorted by `entry_number ASC`, though this function also catches
    duplicate or missing numbers cleanly without modifying any input data.
    """
    expected_entry_number = 1
    expected_prev_hash = GENESIS_PREV_HASH
    checked = 0
    latest_entry_number = 0
    latest_hash = GENESIS_PREV_HASH
    discrepancies: list[dict[str, Any]] = []
    first_broken_at: int | None = None

    for entry in entries:
        checked += 1
        actual_num = int(entry.get("entry_number", -1))
        actual_prev = str(entry.get("prev_hash", ""))
        actual_hash = str(entry.get("entry_hash", ""))
        entry_id = entry.get("_id")

        if actual_num != expected_entry_number:
            if first_broken_at is None:
                first_broken_at = expected_entry_number
            discrepancies.append(
                {
                    "code": DiscrepancyCode.LEDGER_SEQUENCE_GAP.value,
                    "entry_number": actual_num,
                    "expected_entry_number": expected_entry_number,
                    "entry_id": entry_id,
                    "message": (
                        f"Ledger sequence gap/mismatch: expected entry #{expected_entry_number}, "
                        f"found #{actual_num}."
                    ),
                }
            )

        if actual_prev != expected_prev_hash:
            if first_broken_at is None:
                first_broken_at = actual_num
            discrepancies.append(
                {
                    "code": DiscrepancyCode.LEDGER_PREV_HASH_BROKEN.value,
                    "entry_number": actual_num,
                    "entry_id": entry_id,
                    "expected_prev_hash": expected_prev_hash,
                    "actual_prev_hash": actual_prev,
                    "message": f"prev_hash mismatch at entry #{actual_num}.",
                }
            )

        try:
            recomputed_hash = compute_entry_hash(entry)
        except Exception as exc:
            recomputed_hash = ""
            if first_broken_at is None:
                first_broken_at = actual_num
            discrepancies.append(
                {
                    "code": DiscrepancyCode.LEDGER_HASH_TAMPERED.value,
                    "entry_number": actual_num,
                    "entry_id": entry_id,
                    "message": f"Unable to recompute hash at entry #{actual_num}: {exc}",
                }
            )
        else:
            if recomputed_hash != actual_hash:
                if first_broken_at is None:
                    first_broken_at = actual_num
                discrepancies.append(
                    {
                        "code": DiscrepancyCode.LEDGER_HASH_TAMPERED.value,
                        "entry_number": actual_num,
                        "entry_id": entry_id,
                        "expected_hash": recomputed_hash,
                        "actual_hash": actual_hash,
                        "message": f"SHA-256 hash mismatch at entry #{actual_num} (content altered).",
                    }
                )

        expected_entry_number = actual_num + 1
        expected_prev_hash = actual_hash
        latest_entry_number = actual_num
        latest_hash = actual_hash

    return {
        "valid": len(discrepancies) == 0,
        "entries_checked": checked,
        "latest_entry_number": latest_entry_number,
        "latest_hash": latest_hash,
        "broken_at_entry": first_broken_at,
        "discrepancies": discrepancies,
    }
