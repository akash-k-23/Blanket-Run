# 06 — Inventory State Machine

> Visual reference: [diagrams/inventory_state_machine.mmd](diagrams/inventory_state_machine.mmd)

---

## 1. The Seven Inventory States

Every single blanket or jacket registered inside an `inventory_lot` exists in **exactly one** of these seven mutually exclusive states at any instant:

| # | State | Field in `inventory_lots` | Category | Meaning |
|---|---|---|---|---|
| 1 | **Available** | `available_qty` | Mutable | Stored at collection point; free to reserve or withdraw |
| 2 | **Reserved** | `reserved_qty` | Mutable | Promised to a specific verified shelter; not yet dispatched |
| 3 | **In transit** | `in_transit_qty` | Mutable | Dispatched by donor; awaiting two-party custody confirmation or dispute resolution |
| 4 | **Delivered** | `delivered_qty` | **Terminal** | Confirmed received by both shelter & donor (or verified found by Admin) |
| 5 | **Unaccounted** | `unaccounted_qty` | Intermediate | Confirmed missing/shortfall; awaiting Admin investigation resolution |
| 6 | **Withdrawn** | `withdrawn_qty` | **Terminal** | Removed from circulation by donor strictly from `Available` |
| 7 | **Lost** | `lost_qty` | **Terminal** | Concluded permanently lost **only by Admin** after investigation & ≥20-char evidence |

---

## 2. Conservation Invariant (Hard Mathematical Rule)

For every lot `L` at every committed database state:

$$\text{total\_registered\_qty}(L) = A(L) + R(L) + T(L) + D(L) + U(L) + W(L) + X(L)$$

Where:
- $A$ = `available_qty`
- $R$ = `reserved_qty`
- $T$ = `in_transit_qty`
- $D$ = `delivered_qty`
- $U$ = `unaccounted_qty`
- $W$ = `withdrawn_qty`
- $X$ = `lost_qty`

And for every individual state $S \in \{A, R, T, D, U, W, X\}$:
$$S(L) \in \mathbb{Z}_{\ge 0}$$

And for every post-registration transition, the sum of all ledger `qty_deltas` equals **zero**:
$$\sum_{s} \Delta_s = 0$$

*Example:* `STOCK_RESERVED` of 18 → `{"available": -18, "reserved": +18}` → sum = `0`.
*Exception (Creation):* `LOT_REGISTERED` of 50 → `{"available": +50}` sets `total_registered_qty = 50`.

---

## 3. Allowed State Transition Matrix

| Trigger / Business Event | From State | To State(s) | Qty Delta Sum | Actor | Ledger Event |
|---|---|---|---|---|---|
| Register new lot | *(none)* | `Available` | `+N` (initial) | Donor | `LOT_REGISTERED` |
| Withdraw unreserved stock | `Available` | `Withdrawn` | `0` | Owner Donor | `STOCK_WITHDRAWN` |
| Reserve stock for verified shelter | `Available` | `Reserved` | `0` | Owner Donor | `STOCK_RESERVED` |
| Cancel undispatched reservation | `Reserved` | `Available` | `0` | Donor / Admin | `RESERVATION_RELEASED` |
| Dispatch full reservation (`d == r`) | `Reserved` | `In transit` | `0` | Owner Donor | `STOCK_DISPATCHED` |
| Dispatch partial reservation (`d < r`) | `Reserved` | `In transit` (`d`) + `Available` (`r - d`) | `0` | Owner Donor | `STOCK_DISPATCHED` + `PARTIAL_DISPATCH_RELEASE` |
| Shelter enters OTP + count | *(any)* | **NO CHANGE** | `0` | Target Shelter | `SHELTER_COUNT_SUBMITTED` |
| Donor clicks Agree — Perfect match | `In transit` | `Delivered` (`d`) | `0` | Owner Donor | `HANDOVER_CONFIRMED` |
| Donor clicks Agree — Shortfall (`0 < rec < d`) | `In transit` | `Delivered` (`rec`) + `Unaccounted` (`d - rec`) | `0` | Owner Donor | `HANDOVER_CONFIRMED` + `SHORTFALL_RECORDED` |
| Donor clicks Agree — Zero received (`rec == 0`) | `In transit` | `Unaccounted` (`d`) | `0` | Owner Donor | `SHORTFALL_RECORDED` |
| Donor clicks Dispute / Over-receipt | `In transit` | **FROZEN in `In transit`** | `0` | Donor / System | `DISPUTE_OPENED` |
| Admin resolves `UNACCOUNTED`: found | `Unaccounted` | `Delivered` | `0` | Assigned Admin | `DISCREPANCY_RESOLVED` |
| Admin resolves `UNACCOUNTED`: returned | `Unaccounted` | `Available` | `0` | Assigned Admin | `DISCREPANCY_RESOLVED` |
| Admin resolves `UNACCOUNTED`: lost | `Unaccounted` | `Lost` | `0` | Assigned Admin | `DISCREPANCY_RESOLVED` |
| Admin resolves `IN_TRANSIT` dispute: found | `In transit` | `Delivered` | `0` | Assigned Admin | `DISCREPANCY_RESOLVED` |
| Admin resolves `IN_TRANSIT` dispute: returned | `In transit` | `Available` | `0` | Assigned Admin | `DISCREPANCY_RESOLVED` |
| Admin resolves `IN_TRANSIT` dispute: lost *(ADR-008)* | `In transit` → `Unaccounted` → `Lost` | `Lost` (via 2 chained ledger entries) | `0` | Assigned Admin | `SHORTFALL_RECORDED` then `DISCREPANCY_RESOLVED` |

---

## 4. Forbidden Transitions (Explicitly Blocked by Code)

| Forbidden Transition | Why Blocked | Error Code |
|---|---|---|
| `Available` → `Delivered` | Cannot bypass reservation, dispatch, and two-party custody | `409 INVALID_STATE_TRANSITION` |
| `Available` → `Lost` | Only missing post-dispatch goods investigated by Admin can become Lost | `409 INVALID_STATE_TRANSITION` |
| `Reserved` → `Delivered` | Must dispatch and verify custody via OTP + donor ack | `409 INVALID_STATE_TRANSITION` |
| `Reserved` → `Withdrawn` | Must cancel reservation first (returns to `Available`) before withdrawing | `409 INVALID_STATE_TRANSITION` |
| `In transit` → `Lost` *(direct single entry)* | Must enter `Unaccounted` first (ADR-008 enforces two-step ledger trail) | Enforced by service |
| `In transit` → `Withdrawn` | Goods already left collection point; must resolve handover | `409 INVALID_STATE_TRANSITION` |
| `Delivered` → *(anything)* | Terminal immutable state | `409 INVALID_STATE_TRANSITION` |
| `Withdrawn` → *(anything)* | Terminal immutable state | `409 INVALID_STATE_TRANSITION` |
| `Lost` → *(anything)* | Terminal immutable state | `409 INVALID_STATE_TRANSITION` |
| Any transition making a counter `< 0` | Breaks non-negative physics of real items | `409 INSUFFICIENT_STOCK` |
| Any transition triggered by editing `shelter_requests` | Requirement changes must NEVER silently mutate inventory | Design guarantee |

---

## 5. Lot Summary Status Rule

`inventory_lots.status` is derived after every update:
- **`OPEN`**: if `(available_qty + reserved_qty + in_transit_qty + unaccounted_qty) > 0`
- **`CLOSED`**: if `(available_qty + reserved_qty + in_transit_qty + unaccounted_qty) == 0` (every unit is now in terminal states `Delivered`, `Withdrawn`, or `Lost`).

Note: Even a `CLOSED` lot remains permanently queryable and audited by the reconciliation job.

---

## 6. Worked Balance Walkthrough (Lot of 50 Blankets)

| Step | Event | A | R | T | D | U | W | X | Sum |
|---|---|---|---|---|---|---|---|---|---|
| 0 | Register lot of 50 | 50 | 0 | 0 | 0 | 0 | 0 | 0 | **50** |
| 1 | Withdraw 5 damaged | 45 | 0 | 0 | 0 | 0 | 5 | 0 | **50** |
| 2 | Reserve 18 for Shelter A | 27 | 18 | 0 | 0 | 0 | 5 | 0 | **50** |
| 3 | Partial dispatch 15 (3 released) | 30 | 0 | 15 | 0 | 0 | 5 | 0 | **50** |
| 4 | Shelter enters OTP + count = 13 | 30 | 0 | 15 | 0 | 0 | 5 | 0 | **50** *(unchanged!)* |
| 5 | Donor clicks Agree (13 delivered, 2 shortfall) | 30 | 0 | 0 | 13 | 2 | 5 | 0 | **50** |
| 6 | Admin resolves: 1 found, 1 lost (evidence ≥ 20 chars) | 30 | 0 | 0 | 14 | 0 | 5 | 1 | **50** |

Every single row sums exactly to **50**.
