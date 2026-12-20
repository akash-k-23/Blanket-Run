# 14 — Development Roadmap & Demo Execution Plan

This phased roadmap sequences work so all four students unblock each other quickly, hit clean integration checkpoints, and finish with a rock-solid, rehearsed hackathon demo.

---

## Phase Overview

```mermaid
flowchart LR
    P0["Phase 0: Foundation\n(Core, Contracts, rs0, SAM Stub)"] --> P1["Phase 1: Parallel MVP\n(All 4 Modules Independently)"]
    P1 --> P2["Phase 2: Integration\n(Wire Real Services + UI Flows)"]
    P2 --> P3["Phase 3: Hardening\n(Race Tests, Tamper Test, SAM Lint)"]
    P3 --> P4["Phase 4: Demo Polish\n(Seed Data, Script, Viva Prep)"]
```

---

## Phase 0 — Foundation & Contracts *(First ~2–3 Hours, All 4 Members Together)*

**Goal:** Eliminate merge conflicts and let everyone code independently immediately afterward.

| Task | Owner | Done Criteria |
|---|---|---|
| Install local MongoDB Community Server + Compass; initialize single-node replica set `rs0` (optional fallback verified) | All (M2 leads) | `mongosh --eval "rs.status()"` reports `PRIMARY` |
| Create `.gitignore`, `.env.example`, folder skeleton (`backend/`, `frontend/`) | M1 + M2 | Clean initial scaffold PR merged to `main` |
| Create `core/config.py`, `core/database.py`, `core/powertools.py`, `core/errors.py`, `core/security.py`, `core/indexes.py` | M1 (security/config), M2 (db/indexes), M3 (powertools) | `GET /health` returns `transactions_enabled: true` |
| Commit empty router stubs & **service contract stubs** (`IdentityService`, `InventoryService`, `RequestService`, `LedgerService`) | M1, M2, M3, M4 | All 4 routers mount in `main.py` without circular imports |
| Scaffold React + Vite app, `api/client.js`, shared layout, route placeholders | M1 + UI quick sync | `npm run dev` renders shell navbar |
| Create initial `backend/template.yaml` + empty `handlers/*.py` stubs | M3 + M4 | `sam validate --lint` passes cleanly |

**Exit Gate:** Every member can clone `main`, run `uvicorn`, `npm run dev`, `pytest`, and `sam validate --lint` locally!

---

## Phase 1 — Parallel Module Implementation *(Core Build Sprint)*

All four members work concurrently inside their isolated module folders using contract stubs where needed:

| Member | Backend Milestones | Frontend Milestones |
|---|---|---|
| **M1** | Register/login, JWT, RBAC guards, donor/shelter profiles, admin verify/reject API | Login, Register, Donor/Shelter Profiles, Admin Verification Queue |
| **M2** | Collection points, inventory lots, withdraw, atomic reservation, cancel, summary | Collection Points, Lot Manager (7-state bars), Reservations List |
| **M3** | Shelter requirements CRUD, over-allocation flag, needs board sorting, Open-Meteo + Mock adapters, hysteresis engine, weather job | Shelter Urgency Card, Shelter Requests, Donor Needs Board, Admin Weather Monitor |
| **M4** | Dispatch (partial release), OTP crypto/TTL/lock/unlock, blind shelter count, donor ack, investigations (claim/split/≥20ch), append-only ledger hash chain, reconciliation & SLA jobs | Dispatch + One-Time OTP Modal, Shelter Incoming Count, Donor Ack Panel, Investigations UI, Ledger & Reconciliation UI, SLA Alerts |

**Exit Gate:** Each module passes its own Pytest suite using stubs/fixtures and has working screens.

---

## Phase 2 — Full Integration *(Replace Stubs with Real Services)*

1. Wire `InventoryService` (M2) → real `IdentityService.get_shelter_verified_or_raise` (M1) + real `LedgerService.append_event` (M4) + real `RequestService.sync_request_counters` (M3).
2. Wire `RequestService` (M3) → real `IdentityService` (M1) + real `LedgerService` (`URGENCY_CHANGED`, M4).
3. Wire `CustodyLedgerService` (M4) → real `InventoryService.apply_dispatch_transition` / `apply_custody_transition` (M2) + real `RequestService.sync_request_counters` (M3).
4. Wire Donor Needs Board **Reserve Stock** button (M3 UI) → M2's Reserve modal.
5. Wire `/admin/dashboard/overview` aggregating live counts from all 4 modules.
6. Build `backend/scripts/seed_demo_data.py` with realistic Delhi winter scenario:
   - 1 Admin, 2 Donors (1 verified, 1 pending), 3 Shelters (2 verified, 1 pending), 2 Collection Points, 3 Lots, 3 Open Requirements, sample Weather records (including 1 `CRITICAL` and 1 `STALE` shelter).
7. Run all 3 local background jobs once (`weather_trigger`, `reconciliation`, `sla_monitor`).

**Exit Gate:** Complete end-to-end flow works smoothly in browser from signup → verify → lot → cold-night urgency → reserve → partial dispatch → OTP → count → donor ack → investigation → ledger verify!

---

## Phase 3 — Hardening, Verification & Compliance Audit

1. Execute **full Pytest suite** including:
   - Multi-threaded concurrent reservation race test (`INV-02`).
   - Multi-threaded OTP brute-force lock test (`CUS-06`).
   - Duplicate idempotent request tests (`INV-04`, `CUS-14`).
   - Tamper-detection tests (`LDG-02`, `LDG-03`, `LDG-04`).
2. Run **Powertools log audit** — grep logs & DB to confirm **zero** plaintext OTPs, hashes, or passwords leaked.
3. Run `sam validate --lint` and native `sam build` (no `--use-container`).
4. Run `npm run build` and verify zero React runtime errors.
5. Update root `README.md` (with team approval) so it reflects the authoritative MongoDB / local-first architecture instead of the outdated DynamoDB/Amplify/volunteer concept.
6. Cross-check every business rule in `01_PROJECT_OVERVIEW.md` §9 against live behavior.

---

## Phase 4 — Hackathon Demo & Evaluation Prep

### Recommended 6-Minute Live Demo Script
1. **(0:45) Problem & Architecture Pitch:** Show `system_architecture.mmd`; explicitly highlight local-first execution + SAM blueprint + MongoDB Compass.
2. **(1:00) Member 1 — Verification Gate:** Show pending shelter blocked from receiving donations → Admin approves → instantly eligible.
3. **(1:00) Member 3 — Cold-Night Trigger:** Show Donor Needs Board sorted by urgency → trigger Mock Weather `3.0°C` (immediate jump to `CRITICAL`), then `10.5°C` once (held `CRITICAL`, `1/2`), then `10.5°C` again (lowers to `MEDIUM`), plus a `STALE` shelter badge.
4. **(1:00) Member 2 — Atomic Inventory:** Register/inspect lot with 7-state balance bar → reserve 18 blankets → point out Compass document & conservation equation.
5. **(1:30) Member 4 — Two-Party Proof of Custody:** Partial dispatch 15 (3 return to `Available`!) → show one-time 6-digit OTP → shelter submits OTP + count `13` (point out **zero inventory movement!**) → donor clicks Agree (`13 Delivered`, `2 Unaccounted`) → Admin claims investigation, splits `1 found + 1 lost` with ≥20-char evidence note!
6. **(0:45) Member 4 — Honest Ledger Tamper Demo:** Click **Verify Hash Chain** (`VALID`) → edit 1 field directly in MongoDB Compass → click **Verify Hash Chain / Run Reconciliation** → red alert catches exact tampered record (no silent repair!).

### Final Individual Readiness Check
Each member reviews their 4 viva topics in [10_TEAM_TASK_ALLOCATION.md](10_TEAM_TASK_ALLOCATION.md) so anyone can explain both their own module AND how it interacts with the Honest Ledger and inventory conservation invariant.
