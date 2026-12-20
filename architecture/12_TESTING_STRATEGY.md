# 12 — Testing Strategy

> **Goal:** Prove every critical business rule, race condition, cryptographic guarantee, and failure mode automatically using **Pytest** — 100% locally with **zero Docker and zero AWS account**.

---

## 1. Test Pyramid & Environment

| Layer | Tooling | Count Target | Runtime |
|---|---|---|---|
| **Unit Tests** (pure logic: thresholds, hysteresis, OTP HMAC, canonical JSON hash, balance validator, state machine) | `pytest` (no DB needed) | ~35–45 tests | < 1 sec |
| **Integration Tests** (FastAPI routes + service + MongoDB `blanket_run_test`) | `pytest` + `TestClient` + local MongoDB | ~35–45 tests | 5–15 sec |
| **Concurrency / Race Tests** (multi-threaded simultaneous reservations, OTP brute-force, duplicate handover confirms) | `concurrent.futures.ThreadPoolExecutor` against local MongoDB `rs0` | ~6–8 tests | 2–5 sec |
| **Static Serverless Check** | `sam validate --lint` | 1 gate | < 3 sec |
| **Manual / Compass Demo Checks** | React UI + MongoDB Compass tamper test + `npm run build` | Checklist | 5 min |

### Test Database Safety (`tests/conftest.py`)
- Uses a **dedicated test database**: `MONGODB_DB_NAME=blanket_run_test` (never touches demo database `blanket_run`!).
- Fails fast with a clear assertion if `MONGODB_DB_NAME` does not end with `_test`.
- Drops/clears test collections between tests (or per module fixture) and re-runs `ensure_indexes()`.
- Sets `ENABLE_LOCAL_SCHEDULER=false` and `WEATHER_PROVIDER=mock` so tests are 100% deterministic and offline.
- Provides `freeze_time` / injected `clock` helper (no slow `time.sleep(900)` for 15-min OTP expiry or 24h SLA!).

---

## 2. Critical Test Matrix (Must Pass Before Demo)

### 2.1 Identity & Verification (`tests/test_identity/`) — *Member 1*
| Test ID | Scenario | Expected Result |
|---|---|---|
| ID-01 | Register donor & login | `201`, then `200` with valid JWT; password hash not in response |
| ID-02 | Duplicate email signup | `409 EMAIL_ALREADY_EXISTS` |
| ID-03 | Self-register with `role: "ADMIN"` | `403 FORBIDDEN` |
| ID-04 | Unverified shelter tries to post request | `403 SHELTER_NOT_VERIFIED` |
| ID-05 | Donor tries calling `/admin/shelters/{id}/verify` | `403 FORBIDDEN` |
| ID-06 | Shelter A edits Shelter B's profile | `403` / `404` (IDOR blocked) |
| ID-07 | Admin rejects without `rejection_reason` | `422 VALIDATION_ERROR` |
| ID-08 | Admin approves → shelter can now receive stock | `200`, `verification_status == VERIFIED` |
| ID-09 | Invalid / expired JWT | `401 UNAUTHORIZED` |

### 2.2 Donation, Inventory & Concurrency (`tests/test_inventory/`) — *Member 2*
| Test ID | Scenario | Expected Result |
|---|---|---|
| INV-01 | Register lot of 50 | `available=50`, other 6 states `0`, `LOT_REGISTERED` entry #1 created |
| INV-02 | **Race test:** 2 threads simultaneously reserve 15 each from `available=20` | Exactly **1 succeeds (`201`)**, **1 fails (`409 INSUFFICIENT_STOCK`)**; final `available=5, reserved=15` |
| INV-03 | Reserve stock for `PENDING` or `REJECTED` shelter | `403 SHELTER_NOT_VERIFIED`; lot unchanged |
| INV-04 | Duplicate `POST /reservations` with same `Idempotency-Key` | Returns original reservation; stock deducted **once** |
| INV-05 | Same `Idempotency-Key` with different quantity | `409 IDEMPOTENCY_CONFLICT` |
| INV-06 | Withdraw 5 from `Available` | `available -= 5`, `withdrawn += 5`, `STOCK_WITHDRAWN` logged |
| INV-07 | Attempt to withdraw more than `Available` (when rest is `Reserved`) | `409 INSUFFICIENT_STOCK` |
| INV-08 | Cancel `ACTIVE` reservation | `reserved -> available`, `RESERVATION_RELEASED` logged |
| INV-09 | Deactivate collection point with `reserved > 0` | `409 ACTIVE_STOCK_EXISTS` |
| INV-10 | Balance equation invariant after random valid ops | `total_registered == sum(7 states)` always holds |

### 2.3 Shelter Requests & Cold-Night Trigger (`tests/test_shelter_requests/`) — *Member 3*
| Test ID | Scenario | Expected Result |
|---|---|---|
| WTR-01 | Threshold boundaries (`4.0`, `4.01`, `8.0`, `8.01`, `12.0`, `12.01`) | Exact mapping: Critical, High, High, Medium, Medium, Low |
| WTR-02 | Shelter declares `HIGH`, weather is `LOW (20°C)` | `final_urgency == HIGH` (weather never lowers declared!) |
| WTR-03 | Immediate escalation: `LOW → CRITICAL (3°C)` | Updates immediately in **1** reading; logs `URGENCY_CHANGED` |
| WTR-04 | Hysteresis: `CRITICAL → MEDIUM (10°C)` once | Holds `CRITICAL`; `pending_lower_urgency=MEDIUM, count=1` |
| WTR-05 | Hysteresis: 2nd consecutive `MEDIUM (10.5°C)` | Lowers to `MEDIUM`; clears pending; logs `URGENCY_CHANGED` |
| WTR-06 | Hysteresis mismatch: `CRITICAL → LOW` then `MEDIUM` | Holds `CRITICAL`; resets pending to `MEDIUM (count=1)` |
| WTR-07 | API failure during `CRITICAL` (even while pending downgrade) | Preserves `CRITICAL` AND preserves pending state; increments `consecutive_failures` |
| WTR-08 | `last_successful_at` is 6h01m ago | `is_stale == True` |
| WTR-09 | Lower `requested_qty` below `reserved + in_transit + delivered` | Sets `over_allocated=True`, `remaining=0`; **zero** change to `inventory_lots` / `reservations` |
| WTR-10 | Needs board sort order | Sorted `final_urgency_rank DESC`, then `needed_by_date ASC` |

### 2.4 Handover, OTP, Investigations & Honest Ledger (`tests/test_custody_ledger/`) — *Member 4*
| Test ID | Scenario | Expected Result |
|---|---|---|
| CUS-01 | Partial dispatch (15 of 18 reserved) | `reserved=0, in_transit=15, available+=3`; 2 ledger entries |
| CUS-02 | Generate OTP | Returns 6-digit string once; DB doc contains **no plaintext OTP**; hash verifies with HMAC |
| CUS-03 | Invalid payload (`received_qty: -1`) with valid OTP | `422` validation error; OTP stays `ACTIVE` with `failed_attempts=0` |
| CUS-04 | Expired OTP (clock +15m01s) | `410 OTP_EXPIRED`; donor regenerates (old marked `SUPERSEDED`) |
| CUS-05 | 5 failed OTP attempts | 5th returns `423 OTP_LOCKED`; `OTP_LOCKED` logged; donor blocked from regenerating until Admin unlocks |
| CUS-06 | **Race test:** 10 concurrent wrong OTP guesses | `failed_attempts` never exceeds 5; locks exactly once |
| CUS-07 | Shelter submits valid OTP + count = 13 | Handover `AWAITING_DONOR_ACK`; **ZERO inventory movement** (`in_transit` still 15!) |
| CUS-08 | Donor clicks Agree (perfect match) | `in_transit -> delivered`, `CONFIRMED` |
| CUS-09 | Donor clicks Agree (shortfall: 13 of 15) | `delivered += 13`, `unaccounted += 2`, `SHORTFALL` investigation auto-opened |
| CUS-10 | Zero received + Agree | `in_transit -> unaccounted`, `ZERO_RECEIVED` investigation auto-opened |
| CUS-11 | Zero received + Dispute | Frozen in `in_transit`, `DISPUTED_ZERO_RECEIVED` investigation auto-opened |
| CUS-12 | Donor clicks Dispute (on match or shortfall) | Frozen in `in_transit`, `DONOR_DISPUTED` investigation auto-opened |
| CUS-13 | Over-receipt (`received: 18 > dispatched: 15`) | Immediately `DISPUTED (OVER_RECEIPT)` at step 8; zero movement; Donor `AGREE` blocked (`409`) |
| CUS-14 | Duplicate `acknowledge` request (retry / concurrent) | Executes **once**; never double-moves inventory |
| CUS-15 | Investigation resolve with evidence < 20 chars | `422 EVIDENCE_TOO_SHORT` |
| CUS-16 | Investigation resolve with split sum != required | `409 INVALID_SPLIT_SUM` |
| CUS-17 | Investigation resolves `DISPUTED` handover with `confirmed_lost > 0` | Creates **2 sequential ledger entries** (`in_transit → unaccounted`, then `unaccounted → lost`) |
| CUS-18 | 24h SLA overdue job | Sets overdue notified timestamps; **status & inventory unchanged** (no auto-confirm!) |
| LDG-01 | Verify valid hash chain (genesis → latest) | `valid: True`, zero gaps |
| LDG-02 | Tamper 1 byte in `ledger_entries.metadata` directly via PyMongo | `verify-chain` returns `valid: False`, exact `broken_at_entry` |
| LDG-03 | Tamper `inventory_lots.available_qty` directly via PyMongo | Reconciliation reports `LOT_BALANCE_MISMATCH` + `LEDGER_SNAPSHOT_DRIFT` and **leaves DB untouched (no auto-repair!)** |
| LDG-04 | Delete entry #3 directly via PyMongo | `verify-chain` detects `LEDGER_SEQUENCE_GAP` / `LEDGER_PREV_HASH_BROKEN` |
| LDG-05 | Concurrent ledger appends from 10 threads | Strictly monotonic `1..N`, zero forks, valid chain |

---

## 3. Useful Test Commands (Once Implemented)

```powershell
# Run full suite
pytest -v

# Run a single member's module
pytest tests/test_inventory/ -v

# Run with coverage summary
pytest --cov=app --cov-report=term-missing

# Validate AWS SAM blueprint (no Docker, no AWS account)
cd backend; sam validate --lint
```

---

## 4. Pre-Demo Manual Smoke Checklist
- [ ] Start MongoDB (`rs0`), seed clean demo data (`python -m scripts.seed_demo_data`).
- [ ] Open MongoDB Compass and verify all 13 collections and indexes exist.
- [ ] Complete 1 full golden-path delivery (`Reserve → Partial Dispatch → OTP → Shelter Count → Donor Agree`).
- [ ] Complete 1 shortfall + Admin investigation resolution with ≥20-char evidence.
- [ ] Demonstrate Cold-Night Trigger escalation + 2-reading de-escalation in mock mode.
- [ ] Tamper a test lot counter in Compass → click **Run Reconciliation** → confirm red mismatch alert & zero auto-repair.
- [ ] Confirm `npm run build` succeeds with zero console errors.
