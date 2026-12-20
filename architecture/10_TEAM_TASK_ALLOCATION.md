# 10 — Team Task Allocation (25% × 4 Balanced Ownership)

Every team member owns **one complete vertical slice** across React frontend, FastAPI backend, MongoDB operations, Pytest suite, and documentation. This guarantees fair grading, independent parallel development, and minimal merge conflicts.

---

## Balance Summary

| Member | Module | Folder Isolation | Target Contribution |
|---|---|---|---|
| **Member 1** | Identity & Verification | `modules/identity/` · `features/identity/` | **25%** |
| **Member 2** | Donation & Inventory | `modules/inventory/` · `features/inventory/` | **25%** |
| **Member 3** | Shelter Requests & Cold-Night Trigger | `modules/shelter_requests/` · `features/shelter_requests/` | **25%** |
| **Member 4** | Handover, OTP & Honest Ledger | `modules/custody_ledger/` · `features/custody_ledger/` | **25%** |

*Shared Infrastructure Ownership (agreed jointly Day 1):*
- M1 leads `core/security.py` + `core/config.py` + `frontend/src/api/client.js`.
- M2 leads `core/database.py` + `core/indexes.py` + `seed_demo_data.py` (lots/points).
- M3 leads `backend/template.yaml` + `handlers/weather_trigger_handler.py` + `core/powertools.py`.
- M4 leads `handlers/api_handler.py` + `handlers/reconciliation_handler.py` + `handlers/sla_monitor_handler.py`.

---

## Member 1 — Identity and Verification (25%)

### Module Responsibilities
- User registration (`DONOR`, `SHELTER` — block `ADMIN` self-registration) & login.
- Password hashing (Argon2id/bcrypt) and JWT creation/verification.
- RBAC dependency guards (`require_role`, `require_verified_shelter`, `require_verified_donor`, ownership checks).
- Donor and shelter profile creation & updates (including numeric lat/lon + plain-text address).
- Admin verification queue (approve/reject donors & shelters with mandatory rejection reason).
- Cross-module provider methods: `get_shelter_verified_or_raise`, `get_donor_verified_or_raise`, `get_all_verified_shelters`.

### Frontend Screens (`frontend/src/features/identity/`)
- `/login` — Login form & role-based redirect.
- `/register` — Account registration (Donor / Shelter toggle).
- `/donor/profile` — Donor profile setup + verification status badge.
- `/shelter/profile` — Shelter profile setup (address, city, lat/lon) + verification badge.
- `/admin/verifications` — Pending donors & shelters table with Approve/Reject modal.
- Shared `ProtectedRoute` + `Navbar` role switcher.

### Backend Endpoints
- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- `POST /donors/profile`, `GET /donors/profile/me`, `PATCH /donors/profile/me`, `GET /donors/{donor_id}`
- `POST /shelters/profile`, `GET /shelters/profile/me`, `PATCH /shelters/profile/me`, `GET /shelters`, `GET /shelters/{shelter_id}`
- `GET /admin/verifications/pending`, `POST /admin/shelters/{shelter_id}/verify`, `POST /admin/donors/{donor_id}/verify`

### Database Collections
- `users`, `donors`, `shelters` (profile & verification fields).

### Testing Responsibilities (`tests/test_identity/`)
- Duplicate email registration rejected (`409`).
- Attempt to self-register as `ADMIN` blocked (`403`).
- Expired/tampered/missing JWT returns `401`.
- Cross-role access blocked (`DONOR` hitting `/admin/*` → `403`).
- Ownership/IDOR checks (Shelter A cannot edit Shelter B).
- Rejection without reason fails (`422`); re-decision fails (`409`).
- `get_shelter_verified_or_raise` blocks `PENDING`/`REJECTED` shelters.

### Expected Deliverables
- Working JWT auth + RBAC dependencies + M1 service contract & stub.
- Seeded admin, verified donor, pending shelter, and verified shelters.
- Full verification UI flow + passing Pytest suite.

### Individual Evaluation (Viva) Prep Topics
- Password hashing (Argon2id/bcrypt) vs encryption; why salts matter.
- Stateless JWT structure (Header.Payload.Signature), HS256 vs RS256, token expiry & revocation tradeoffs.
- RBAC vs object-level ownership (preventing IDOR).
- Why verification is enforced server-side (not just hiding buttons in React).

---

## Member 2 — Donation and Inventory (25%)

### Module Responsibilities
- Donor collection point CRUD & safe deactivation guard.
- Inventory lot creation (blankets/jackets, 7-state initialization, `LOT_REGISTERED` ledger event).
- Stock withdrawal strictly from `Available` (`STOCK_WITHDRAWN`).
- Atomic stock reservation for verified shelters (`STOCK_RESERVED`) with `Idempotency-Key`.
- Undispatched reservation cancellation (`RESERVATION_RELEASED`).
- Conservation invariant checks & `inventory/summary` aggregation.
- Cross-module provider methods: `apply_dispatch_transition`, `apply_custody_transition`.
- Local MongoDB replica-set (`rs0`) helper & transaction context manager (`core/database.py`).

### Frontend Screens (`frontend/src/features/inventory/`)
- `/donor/collection-points` — Create/edit/deactivate storage points.
- `/donor/inventory` — Register lot modal, lot list with 7-state progress bar & exact balance pill (`50 = A+R+T+D+U+W+X`), Withdraw modal.
- `/donor/reservations` — Active/dispatched/cancelled reservations list, Reserve Stock modal (triggered from Needs Board), Cancel Reservation action.
- `/admin/inventory` — Global 7-state inventory summary table & lot drill-down.

### Backend Endpoints
- `POST /collection-points`, `GET /collection-points`, `PATCH /collection-points/{cp_id}`
- `POST /inventory/lots`, `GET /inventory/lots`, `GET /inventory/lots/{lot_id}`, `POST /inventory/lots/{lot_id}/withdraw`, `GET /inventory/summary`
- `POST /reservations`, `GET /reservations`, `GET /reservations/{res_id}`, `POST /reservations/{res_id}/cancel`

### Database Collections
- `collection_points`, `inventory_lots`, `reservations`.

### Testing Responsibilities (`tests/test_inventory/`)
- **Concurrency race test:** Two simultaneous threads/requests reserving `15` each from `available = 20` → exactly 1 succeeds (`201`), 1 fails (`409 INSUFFICIENT_STOCK`), final `available = 5, reserved = 15`.
- Reservation for unverified shelter blocked (`403 SHELTER_NOT_VERIFIED`).
- Duplicate `Idempotency-Key` returns same reservation without double-deducting.
- Different payload with same `Idempotency-Key` fails (`409 IDEMPOTENCY_CONFLICT`).
- Cannot withdraw from `Reserved` or `In transit`; cannot deactivate collection point with active stock.
- Balance equation holds after every operation.

### Expected Deliverables
- Atomic `find_one_and_update` inventory layer + replica-set transaction helper.
- Clean M2 service contract & stub for Member 4.
- Collection points, lot management, reservation UI + passing concurrency tests.

### Individual Evaluation (Viva) Prep Topics
- Check-then-act race conditions (TOCTOU) and how MongoDB conditional `find_one_and_update` prevents overselling.
- Single-document atomicity vs multi-document ACID transactions (standalone MongoDB vs replica set `rs0`).
- Idempotency keys and handling network retries safely.
- The 7-state conservation invariant and why `total_registered_qty` is immutable.

---

## Member 3 — Shelter Requests and Cold-Night Trigger (25%)

### Module Responsibilities
- Shelter blanket/jacket requirements CRUD (verified shelters only).
- Safe requirement lowering rule (`over_allocated = true`, never mutating reservations/inventory).
- Open donor needs board sorted by `final_urgency_rank DESC, needed_by_date ASC`.
- Weather provider abstraction (`OpenMeteoAdapter` + `MockWeatherAdapter`).
- Cold-Night Trigger threshold calculation, non-lowering `max(declared, weather)`, and 2-consecutive-reading hysteresis.
- Failure preservation & 6-hour stale weather notice computation.
- Propagation to `shelter_requests` + `URGENCY_CHANGED` ledger entries.
- Scheduled job (`app/jobs/weather_trigger.py`) + AWS SAM `template.yaml` & `weather_trigger_handler.py` validation.
- Cross-module provider methods: `sync_request_counters`, `get_urgency_for_shelter`.

### Frontend Screens (`frontend/src/features/shelter_requests/`)
- `/shelter/dashboard` — Prominent Urgency Badge card, weather reason, pending de-escalation (`1/2`), stale notice banner.
- `/shelter/requests` — Create/edit/cancel requirements with over-allocation warning if lowered below committed totals.
- `/donor/needs-board` — Sorted open requirements with urgency badges, temp reason, stale pill, and **Reserve Stock** trigger (opens M2 modal).
- `/admin/weather` — All verified shelters' forecasts, urgency levels, failures, stale status, **Refresh Weather Now** button (+ mock temp simulator for local demo).

### Backend Endpoints
- `POST /shelter-requests`, `GET /shelter-requests/board`, `GET /shelter-requests/me`, `GET /shelter-requests/{req_id}`, `PATCH /shelter-requests/{req_id}`, `POST /shelter-requests/{req_id}/cancel`
- `GET /weather/shelters/me`, `GET /weather/shelters`, `GET /weather/shelters/{shelter_id}/history`, `POST /admin/weather/refresh`

### Database Collections
- `shelter_requests`, `weather_records`, `shelters.weather_state` sub-document, `system_settings.cold_night_config`.

### Testing Responsibilities (`tests/test_shelter_requests/`)
- Exact boundary tests: `4.0°C` = Critical, `4.01°C` = High, `8.0°C` = High, `8.01°C` = Medium, `12.0°C` = Medium, `12.01°C` = Low.
- Weather `LOW` never lowers shelter-declared `HIGH`.
- Immediate escalation (`LOW → CRITICAL` in 1 reading).
- Hysteresis de-escalation (`CRITICAL → MEDIUM` takes 2 consecutive agreeing readings; `LOW` then `MEDIUM` holds `CRITICAL`).
- API failure preserves urgency and pending counter; `>= 6h` triggers stale flag.
- Lowering `requested_qty` below committed sets `over_allocated = true` without mutating inventory.
- Needs board sort order verification (`final_urgency_rank DESC`, `needed_by_date ASC`).
- `sam validate --lint` passes cleanly.

### Expected Deliverables
- Working Open-Meteo + Mock weather adapters, hysteresis engine, and scheduled job.
- Validated `backend/template.yaml` + Powertools-instrumented Lambda handler stubs.
- Needs board, shelter urgency card, admin weather monitor + passing Pytest suite.

### Individual Evaluation (Viva) Prep Topics
- Why hysteresis (asymmetric escalation vs de-escalation) matters in real emergency alerting.
- Adapter/Strategy pattern for swapping Open-Meteo vs Mock weather fixtures.
- Stale-data indicators and graceful degradation on external API failure.
- AWS SAM `template.yaml` structure, EventBridge schedules, and why `sam validate` works without Docker/AWS.

---

## Member 4 — Handover, OTP and Honest Ledger (25%)

### Module Responsibilities
- Dispatch workflow (including partial dispatch releasing undispatched qty to `Available`).
- CSPRNG 6-digit OTP generation (shown once, 15-min TTL, HMAC-SHA256 hashed, 5-attempt lock, partial unique active index, admin unlock).
- Shelter count submission (zero inventory movement! Auto-dispute on over-receipt).
- Donor independent acknowledgement (`AGREE` / `DISPUTE`, perfect match, agreed shortfall, zero-received).
- Idempotency protection on every custody step.
- Admin investigation workflow (claim, side-by-side timeline, split resolution, ≥20-char evidence, two-step `In transit → Unaccounted → Lost`).
- Append-only `ledger_entries` service + SHA-256 canonical hash chaining + chain verification endpoint.
- Scheduled **Reconciliation Job** (4 checks, reports only — never auto-repairs!).
- 24-hour SLA overdue monitor job (**never auto-confirms**).
- Lambda handler wrappers (`api_handler.py`, `reconciliation_handler.py`, `sla_monitor_handler.py`) using Mangum + Powertools.

### Frontend Screens (`frontend/src/features/custody_ledger/`)
- `/handovers/{id}` — Shared detail timeline, Dispatch form, One-Time OTP modal (with countdown & warning), Donor Agree/Dispute panel (Agree hidden on over-receipt).
- `/shelter/incoming` — Incoming `IN_TRANSIT` handovers with blind physical count + 6-digit OTP entry form.
- `/admin/investigations` & `/admin/investigations/{id}` — Queue, Claim button, side-by-side counts, ledger timeline, split-quantity calculator with live sum validation + ≥20-char evidence counter.
- `/admin/ledger` — Immutable ledger table, filters, **Verify Hash Chain** button, **Run Reconciliation** button + discrepancy report view.
- `/admin/sla-overdue` — Overdue >24h handovers + Locked OTP Unlock button.

### Backend Endpoints
- `POST /handovers/dispatch`, `GET /handovers`, `GET /handovers/{id}`
- `POST /handovers/{id}/otp`, `POST /handovers/{id}/shelter-count`, `POST /admin/handovers/{id}/unlock-otp`
- `POST /handovers/{id}/acknowledge`
- `GET /ledger`, `GET /ledger/{entry_number}`, `GET /ledger/verify-chain`
- `GET /admin/reconciliation/latest`, `POST /admin/reconciliation/run`
- `GET /investigations`, `GET /investigations/{id}`, `POST /investigations/{id}/claim`, `POST /investigations/{id}/resolve`
- `GET /admin/sla-overdue`, `GET /admin/dashboard/overview` *(aggregating M1/M2/M3/M4 summaries)*

### Database Collections
- `handovers`, `otp_records`, `ledger_entries`, `investigations`, `system_settings.ledger_sequence`, `system_settings.last_reconciliation`.

### Testing Responsibilities (`tests/test_custody_ledger/`)
- Partial dispatch releases exact undispatched qty to `Available`.
- OTP shown once; plaintext never present in MongoDB or logs.
- Expired OTP (>15 min) rejected (`410`); donor can regenerate; max 5 regenerations enforced.
- 5th wrong OTP locks (`423`); concurrent wrong attempts cannot bypass cap; admin unlock required.
- Shelter submitting valid OTP + count moves **zero** inventory.
- Duplicate dispatch / shelter-count / acknowledge requests never double-move stock.
- Perfect match, agreed shortfall, zero-received (both Agree & Dispute), donor dispute, and over-receipt (auto-dispute, Agree blocked).
- Investigation resolution validates sum and ≥20-char evidence; Lost passes through `Unaccounted`.
- 24h SLA monitor flags overdue without auto-confirming.
- **Tamper test:** Modifying a ledger field or lot counter in DB causes `verify-chain` / reconciliation to report exact mismatch without modifying data.

### Expected Deliverables
- Complete custody workflow, crypto OTP module, append-only hash-chained ledger, reconciliation & SLA jobs.
- Clean `LedgerService` contract & stub available on Day 1 for M2 and M3.
- All handover, investigation, ledger & SLA screens + passing Pytest suite.

### Individual Evaluation (Viva) Prep Topics
- Cryptographic OTP storage (CSPRNG, per-OTP salt + HMAC-SHA256 pepper, constant-time compare).
- Canonical JSON serialization & SHA-256 hash chaining (and why BSON Dates are avoided in hash payloads).
- Difference between hash-chained append-only database ledger and a blockchain (no consensus/mining/gas).
- Defense in depth: why reconciliation reports discrepancies instead of auto-repairing.
- Why auto-confirming after 24h would break accountability.
