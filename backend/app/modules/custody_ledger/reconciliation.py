"""Read-only 4-check Reconciliation Engine for Member 4.

GOLDEN RULE (architecture/08_HONEST_LEDGER_DESIGN.md):
Reconciliation REPORTS inconsistencies — it NEVER silently repairs, overwrites,
or adjusts `inventory_lots` or `ledger_entries`.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Any

from app.modules.custody_ledger.constants import (
    ActorRole,
    DiscrepancyCode,
    INVENTORY_STATE_FIELDS,
    LedgerEventType,
    RECONCILIATION_RUN_PREFIX,
    ReconciliationStatus,
    SHORT_TO_LOT_FIELD,
    utc_iso_z,
    utc_now,
)
from app.modules.custody_ledger.ledger import verify_hash_chain
from app.modules.custody_ledger.repository import CustodyRepository, LedgerRepository

logger = logging.getLogger("blanket-run-reconciliation")


def _zero_state_map() -> dict[str, int]:
    return {field: 0 for field in INVENTORY_STATE_FIELDS}


def run_reconciliation(
    *,
    custody_repo: CustodyRepository,
    ledger_repo: LedgerRepository,
    ledger_service: Any | None = None,
    clock=utc_now,
    correlation_id: str | None = None,
    emit_ledger_event: bool = True,
) -> dict[str, Any]:
    """Execute all 4 independent reconciliation checks WITHOUT mutating business data.

    Checks performed:
    1. Balance Equation Check (`total_registered_qty == sum(7 states)` & all `>= 0`).
    2. Ledger Replay vs. Lot Snapshot (`qty_deltas` sum per lot == current lot counters).
    3. Hash Chain & Continuity Check (entry_number 1..N, prev_hash links, SHA-256 hash).
    4. Cross-Collection Consistency Check (ACTIVE reservations vs `reserved_qty`,
       in-transit/awaiting/disputed handovers vs `in_transit_qty`, open UNACCOUNTED
       investigations vs `unaccounted_qty`).
    """
    now = clock()
    run_id = f"{RECONCILIATION_RUN_PREFIX}_{now.strftime('%Y%m%d_%H%M%S')}"
    discrepancies: list[dict[str, Any]] = []

    lots = custody_repo.list_all_lots()
    entries = ledger_repo.list_all_entries_ordered()
    active_reservations = custody_repo.list_active_reservations()
    in_transit_handovers = custody_repo.list_active_in_transit_handovers()
    open_unaccounted_invs = custody_repo.list_open_unaccounted_investigations()

    # ------------------------------------------------------------------
    # Check 1: Balance Equation & Non-Negative Check on every lot
    # ------------------------------------------------------------------
    lots_by_id: dict[str, dict[str, Any]] = {}
    for lot in lots:
        lot_id = str(lot["_id"])
        lots_by_id[lot_id] = lot

        for field in INVENTORY_STATE_FIELDS:
            val = int(lot.get(field, 0))
            if val < 0:
                discrepancies.append(
                    {
                        "check": "BALANCE_EQUATION",
                        "code": DiscrepancyCode.NEGATIVE_STOCK.value,
                        "lot_id": lot_id,
                        "field": field,
                        "actual": val,
                        "message": f"Lot {lot_id} has negative stock in {field}: {val}.",
                    }
                )

        total_registered = int(lot.get("total_registered_qty", 0))
        state_sum = sum(int(lot.get(f, 0)) for f in INVENTORY_STATE_FIELDS)
        if total_registered != state_sum:
            discrepancies.append(
                {
                    "check": "BALANCE_EQUATION",
                    "code": DiscrepancyCode.LOT_BALANCE_MISMATCH.value,
                    "lot_id": lot_id,
                    "expected_total": total_registered,
                    "actual_sum": state_sum,
                    "message": (
                        f"Lot {lot_id} balance mismatch: total_registered_qty={total_registered} "
                        f"!= sum(7 states)={state_sum}."
                    ),
                }
            )

    # ------------------------------------------------------------------
    # Check 2: Ledger Replay vs. Lot Snapshot
    # ------------------------------------------------------------------
    replayed_by_lot: dict[str, dict[str, int]] = defaultdict(_zero_state_map)
    for entry in entries:
        lot_id = entry.get("lot_id")
        qty_deltas = entry.get("qty_deltas") or {}
        if not lot_id or not qty_deltas:
            continue
        bucket = replayed_by_lot[str(lot_id)]
        for key, delta in qty_deltas.items():
            field = SHORT_TO_LOT_FIELD.get(str(key))
            if field is not None:
                bucket[field] += int(delta)

    # Only flag drift for lots that have ledger entries (or where ledger references unknown lot)
    all_replayed_lot_ids = set(replayed_by_lot.keys())
    for lot_id, lot in lots_by_id.items():
        if lot_id not in all_replayed_lot_ids:
            continue
        replayed = replayed_by_lot[lot_id]
        for field in INVENTORY_STATE_FIELDS:
            expected_val = replayed[field]
            actual_val = int(lot.get(field, 0))
            if expected_val != actual_val:
                discrepancies.append(
                    {
                        "check": "LEDGER_REPLAY",
                        "code": DiscrepancyCode.LEDGER_SNAPSHOT_DRIFT.value,
                        "lot_id": lot_id,
                        "field": field,
                        "expected_from_ledger": expected_val,
                        "actual_in_lot": actual_val,
                        "message": (
                            f"Lot {lot_id} drift on {field}: ledger replay={expected_val}, "
                            f"lot snapshot={actual_val}."
                        ),
                    }
                )

    for lot_id in sorted(all_replayed_lot_ids - set(lots_by_id.keys())):
        discrepancies.append(
            {
                "check": "LEDGER_REPLAY",
                "code": DiscrepancyCode.LEDGER_SNAPSHOT_DRIFT.value,
                "lot_id": lot_id,
                "message": f"Ledger references lot {lot_id} which is missing from inventory_lots.",
            }
        )

    # ------------------------------------------------------------------
    # Check 3: Hash Chain & Sequence Continuity
    # ------------------------------------------------------------------
    chain_result = verify_hash_chain(entries)
    if not chain_result["valid"]:
        for issue in chain_result["discrepancies"]:
            discrepancies.append({"check": "HASH_CHAIN", **issue})

    # ------------------------------------------------------------------
    # Check 4: Cross-Collection Consistency (reservations, handovers, investigations)
    # ------------------------------------------------------------------
    reserved_by_lot: dict[str, int] = defaultdict(int)
    for res in active_reservations:
        reserved_by_lot[str(res["lot_id"])] += int(res.get("reserved_qty", 0))

    in_transit_by_lot: dict[str, int] = defaultdict(int)
    for hnd in in_transit_handovers:
        in_transit_by_lot[str(hnd["lot_id"])] += int(hnd.get("dispatched_qty", 0))

    unaccounted_by_lot: dict[str, int] = defaultdict(int)
    for inv in open_unaccounted_invs:
        unaccounted_by_lot[str(inv["lot_id"])] += int(inv.get("discrepancy_qty", 0))

    for lot_id, lot in lots_by_id.items():
        lot_reserved = int(lot.get("reserved_qty", 0))
        res_sum = reserved_by_lot.get(lot_id, 0)
        if lot_reserved != res_sum:
            discrepancies.append(
                {
                    "check": "CROSS_COLLECTION",
                    "code": DiscrepancyCode.RESERVATION_SUM_MISMATCH.value,
                    "lot_id": lot_id,
                    "lot_reserved_qty": lot_reserved,
                    "active_reservations_sum": res_sum,
                    "message": (
                        f"Lot {lot_id} reserved_qty={lot_reserved} does not match ACTIVE "
                        f"reservations sum={res_sum}."
                    ),
                }
            )

        lot_in_transit = int(lot.get("in_transit_qty", 0))
        hnd_sum = in_transit_by_lot.get(lot_id, 0)
        if lot_in_transit != hnd_sum:
            discrepancies.append(
                {
                    "check": "CROSS_COLLECTION",
                    "code": DiscrepancyCode.IN_TRANSIT_SUM_MISMATCH.value,
                    "lot_id": lot_id,
                    "lot_in_transit_qty": lot_in_transit,
                    "active_handovers_sum": hnd_sum,
                    "message": (
                        f"Lot {lot_id} in_transit_qty={lot_in_transit} does not match active "
                        f"handovers sum={hnd_sum}."
                    ),
                }
            )

        lot_unaccounted = int(lot.get("unaccounted_qty", 0))
        inv_sum = unaccounted_by_lot.get(lot_id, 0)
        if lot_unaccounted != inv_sum:
            discrepancies.append(
                {
                    "check": "CROSS_COLLECTION",
                    "code": DiscrepancyCode.UNACCOUNTED_SUM_MISMATCH.value,
                    "lot_id": lot_id,
                    "lot_unaccounted_qty": lot_unaccounted,
                    "open_unaccounted_investigations_sum": inv_sum,
                    "message": (
                        f"Lot {lot_id} unaccounted_qty={lot_unaccounted} does not match open "
                        f"UNACCOUNTED investigations sum={inv_sum}."
                    ),
                }
            )

    status = (
        ReconciliationStatus.HEALTHY.value
        if len(discrepancies) == 0
        else ReconciliationStatus.MISMATCH_FOUND.value
    )

    report = {
        "run_id": run_id,
        "status": status,
        "checked_at": utc_iso_z(now),
        "lots_checked": len(lots),
        "ledger_entries_checked": chain_result["entries_checked"],
        "latest_entry_number": chain_result["latest_entry_number"],
        "chain_valid": chain_result["valid"],
        "discrepancies": discrepancies,
    }

    # Save snapshot in system_settings.last_reconciliation (NEVER touches lots/ledger rows)
    custody_repo.save_reconciliation_report(report)

    if discrepancies:
        logger.error(
            "Reconciliation mismatch detected (report-only, zero auto-repair): "
            "run_id=%s count=%d codes=%s",
            run_id,
            len(discrepancies),
            sorted({d["code"] for d in discrepancies}),
        )
        # Append a single audit event only if chain itself is intact & writable
        if emit_ledger_event and ledger_service is not None and chain_result["valid"]:
            try:
                ledger_service.append_event(
                    None,
                    event_type=LedgerEventType.RECONCILIATION_MISMATCH.value,
                    actor_user_id="SYSTEM_RECONCILIATION",
                    actor_role=ActorRole.SYSTEM.value,
                    qty_deltas={},
                    metadata={
                        "run_id": run_id,
                        "mismatch_count": len(discrepancies),
                        "summary_codes": sorted({d["code"] for d in discrepancies}),
                    },
                    correlation_id=correlation_id or run_id,
                )
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Failed to append RECONCILIATION_MISMATCH ledger event: %s", exc)
    else:
        logger.info(
            "Reconciliation healthy: run_id=%s lots=%d entries=%d",
            run_id,
            len(lots),
            chain_result["entries_checked"],
        )

    return report
