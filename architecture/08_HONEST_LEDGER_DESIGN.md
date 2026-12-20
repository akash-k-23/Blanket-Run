# 08 — Honest Ledger Design (Append-Only Hash-Chained Audit Log)

> **Purpose:** Guarantee a permanent, tamper-evident, mathematically reconcilable record of every meaningful event in Blanket Run – Warm Chain — using standard cryptographic hash chaining inside **MongoDB Community Server** (no blockchain required).

---

## 1. Core Immutability Guarantees (Defense in Depth)

1. **Repository Layer:** `LedgerRepository` exposes **ONLY** `insert_entry()`, `find_entries()`, and `get_by_entry_number()`. There are literally **no** `update_*` or `delete_*` methods in code.
2. **API Layer:** `/api/v1/ledger` exposes **ONLY** `GET` endpoints. Any correction (e.g., found blanket, wrong count) must be a **new append-only entry** (`DISCREPANCY_RESOLVED`).
3. **Database Layer (Operational Best Practice):** In production-like local setup, the application MongoDB user should have `find` + `insert` privileges ONLY (no `update`/`remove`/`drop`) on `ledger_entries`.
4. **Cryptographic Verification:** Even if someone connects via **MongoDB Compass** with admin privileges and silently edits `qty_deltas` or deletes a row, `GET /api/v1/ledger/verify-chain` and the **Reconciliation Job** immediately catch the broken hash or missing `entry_number`.

---

## 2. Cryptographic Hash Chain Specification (`hash_version = "v1"`)

### Genesis Entry
For `entry_number = 1`:
```python
GENESIS_PREV_HASH = "0" * 64  # 64 ASCII zero characters
```

### Canonical Payload & SHA-256 Computation
To ensure hashes match deterministically across Python runs, restarts, and MongoDB BSON serialization:

```python
import hashlib, json

def compute_entry_hash(entry: dict) -> str:
    canonical_payload = {
        "hash_version": "v1",
        "entry_number": int(entry["entry_number"]),
        "prev_hash": entry["prev_hash"],
        "event_type": entry["event_type"],
        "actor_user_id": entry["actor_user_id"],
        "actor_role": entry["actor_role"],
        "lot_id": entry.get("lot_id"),
        "shelter_id": entry.get("shelter_id"),
        "donor_id": entry.get("donor_id"),
        "reservation_id": entry.get("reservation_id"),
        "handover_id": entry.get("handover_id"),
        "investigation_id": entry.get("investigation_id"),
        "qty_deltas": {k: int(v) for k, v in sorted(entry.get("qty_deltas", {}).items())},
        "metadata": entry.get("metadata", {}),
        "occurred_at": entry["occurred_at"],  # Exact UTC ISO-8601 string with 'Z', never BSON Date
    }
    encoded = json.dumps(
        canonical_payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
```

### Why `entry_number` + `prev_hash` + `entry_hash` ALL Have Unique Indexes
- Unique `entry_number` prevents forks/duplicates at the same position.
- Unique `prev_hash` prevents two entries from chaining off the same parent (strictly linear chain!).
- Unique `entry_hash` guarantees content uniqueness.

### Handling Concurrent Ledger Writes
1. Inside a **Replica Set transaction (`rs0`)**:
   - Atomically read & increment `system_settings._id = "ledger_sequence"` (`seq += 1`, fetch previous `last_hash`).
   - Build entry with `entry_number = seq`, `prev_hash = previous_last_hash`, compute `entry_hash`.
   - Insert into `ledger_entries`.
   - Update `system_settings.ledger_sequence.last_hash = entry_hash`.
   - WiredTiger write-conflict detection serializes concurrent transactions cleanly; retry transient `WriteConflict` up to 5 times with tiny jitter backoff.
2. In **Standalone fallback mode**:
   - Use `find_one_and_update` on `ledger_sequence` or read latest `entry_number` + retry loop up to 5 times on `DuplicateKeyError` (`entry_number` or `prev_hash`), ensuring **no** gap or fork ever lands in `ledger_entries`.

---

## 3. Complete Event Type Registry

| `event_type` | Emitter Module | `qty_deltas` Example | Key `metadata` Fields |
|---|---|---|---|
| `LOT_REGISTERED` | M2 | `{"available": 50}` | `item_type`, `condition`, `total_registered_qty`, `collection_point_id` |
| `STOCK_RESERVED` | M2 | `{"available": -18, "reserved": 18}` | `shelter_request_id`, `reserved_qty`, `over_allocated_warning` |
| `RESERVATION_RELEASED` | M2 | `{"reserved": -18, "available": 18}` | `reason` |
| `STOCK_WITHDRAWN` | M2 | `{"available": -5, "withdrawn": 5}` | `reason` |
| `STOCK_DISPATCHED` | M4 | `{"reserved": -15, "in_transit": 15}` | `dispatched_qty`, `reserved_qty_snapshot` |
| `PARTIAL_DISPATCH_RELEASE` | M4 | `{"reserved": -3, "available": 3}` | `released_qty`, `reason: "PARTIAL_DISPATCH"` |
| `OTP_LOCKED` | M4 | `{}` | `otp_id`, `failed_attempts: 5` *(NO OTP code!)* |
| `SHELTER_COUNT_SUBMITTED` | M4 | `{}` | `dispatched_qty`, `shelter_received_qty`, `is_over_receipt` |
| `HANDOVER_CONFIRMED` | M4 | `{"in_transit": -13, "delivered": 13}` | `outcome: "PERFECT_MATCH" \| "AGREED_SHORTFALL"` |
| `SHORTFALL_RECORDED` | M4 | `{"in_transit": -2, "unaccounted": 2}` | `reason: "SHORTFALL" \| "ZERO_RECEIVED" \| "DISPUTE_TO_LOST_STAGE"` |
| `DISPUTE_OPENED` | M4 | `{}` | `dispute_reason`, `dispatched_qty`, `shelter_received_qty` |
| `DISCREPANCY_RESOLVED` | M4 | `{"unaccounted": -2, "delivered": 1, "lost": 1}` | `found_at_shelter_qty`, `returned_to_donor_qty`, `confirmed_lost_qty`, `evidence_note` *(>=20 chars)*, `over_receipt_note` |
| `URGENCY_CHANGED` | M3 | `{}` | `previous_final_urgency`, `new_final_urgency`, `weather_urgency`, `shelter_declared_urgency`, `forecast_min_temp_c`, `trigger` |
| `RECONCILIATION_MISMATCH` | M4 (Job) | `{}` | `run_id`, `mismatch_count`, `summary_codes` *(never alters inventory!)* |

> **Critical rule for `metadata`:** Never include `otp_code`, `otp_hash`, `otp_salt`, `password_hash`, or JWT tokens inside `ledger_entries`.

---

## 4. Scheduled Reconciliation Job (`app/jobs/reconciliation.py`)

**Golden Rule:** Reconciliation **REPORTS inconsistencies — it NEVER silently repairs, overwrites, or adjusts inventory lots or ledger entries.**

### Four Independent Verification Checks

| # | Check Name | Exact Verification Logic | Mismatch Code |
|---|---|---|---|
| 1 | **Balance Equation Check** | For every `inventory_lots` doc: verify `total_registered_qty == available + reserved + in_transit + delivered + unaccounted + withdrawn + lost` AND every field `>= 0`. | `LOT_BALANCE_MISMATCH` / `NEGATIVE_STOCK` |
| 2 | **Ledger Replay vs. Lot Snapshot** | Replay all `ledger_entries` grouped by `lot_id` in ascending `entry_number` order, sum `qty_deltas` per state, and compare every single one of the 7 counters against the current `inventory_lots` document. | `LEDGER_SNAPSHOT_DRIFT` |
| 3 | **Hash Chain & Continuity Check** | Walk `ledger_entries` sorted by `entry_number ASC`: verify `entry_number == expected` (starts at `1`, zero gaps!), verify `prev_hash == previous_entry.entry_hash` (or `GENESIS_PREV_HASH` for #1), and recompute `compute_entry_hash(entry) == entry.entry_hash`. | `LEDGER_SEQUENCE_GAP` / `LEDGER_PREV_HASH_BROKEN` / `LEDGER_HASH_TAMPERED` |
| 4 | **Cross-Collection Consistency Check** | Sum `ACTIVE` reservations' `reserved_qty` per lot and compare with `lot.reserved_qty`; sum `IN_TRANSIT` / `AWAITING_DONOR_ACK` / `DISPUTED` handovers' `dispatched_qty` per lot and compare with `lot.in_transit_qty`. Check open `UNACCOUNTED` investigations match `lot.unaccounted_qty`. | `RESERVATION_SUM_MISMATCH` / `IN_TRANSIT_SUM_MISMATCH` / `UNACCOUNTED_SUM_MISMATCH` |

### Output Report Stored in `system_settings._id = "last_reconciliation"`
```json
{
  "_id": "last_reconciliation",
  "run_id": "rec_20261220_060000",
  "status": "HEALTHY",
  "checked_at": "2026-12-20T06:00:00Z",
  "lots_checked": 8,
  "ledger_entries_checked": 42,
  "latest_entry_number": 42,
  "discrepancies": []
}
```
If `discrepancies` is non-empty:
- `status` is set to `"MISMATCH_FOUND"`.
- Emits Powertools ERROR log + `ReconciliationMismatchCount` metric.
- Appends a single `RECONCILIATION_MISMATCH` ledger event (only if the ledger chain itself is writable; never fails the report if chain is broken).
- Surfaces a prominent **red Integrity Alert Banner** on `/admin/dashboard/overview` and `/admin/ledger`.

### Hackathon Demo Tip (Live Tamper Detection!)
During evaluation, a team member can open **MongoDB Compass**, edit `available_qty` on a lot (or tweak a word in `ledger_entries.metadata`), click **Run Reconciliation** or **Verify Hash Chain** in the Admin UI, and immediately watch Warm Chain catch the exact tampered `lot_id` or `entry_number`! *(Remember to restore the test DB or seed fresh afterward.)*
