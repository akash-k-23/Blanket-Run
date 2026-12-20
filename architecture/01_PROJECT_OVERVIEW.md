# 01 — Project Overview: Blanket Run – Warm Chain

> **Status:** Architecture & Planning Specification (Pre-Implementation)
> **Scope Authority:** This document set inside `architecture/` is the single source of truth for the hackathon MVP. No application source code has been written yet.

---

## 1. Executive Summary

**Blanket Run – Warm Chain** is a winter donation coordination and accountability platform that connects **donors** holding spare blankets and jackets with **verified shelters** that need them. Unlike simple donation boards, Warm Chain prioritizes cold-weather emergencies automatically, guarantees inventory cannot be double-promised, requires two-party proof of custody before items count as delivered, and records every movement in an immutable hash-chained ledger.

### Core Design Goals
1. **Fair, Weather-Aware Prioritization** — Surface the coldest shelters first using deterministic forecast thresholds with anti-flap hysteresis.
2. **Zero Double-Promising** — Enforce atomic conditional stock reservation so concurrent requests can never oversell an inventory lot.
3. **Verifiable Custody** — Require both the shelter (OTP + independent physical count) and the donor (explicit Agree/Dispute) to complete a handover.
4. **Tamper-Evident Accountability** — Record every significant event in an append-only, sequentially numbered, SHA-256 hash-chained ledger reconciled periodically against live inventory.
5. **Zero-Cost Local-First Engineering** — Run completely locally without an AWS account, Docker Desktop, or paid APIs, while structuring Python handlers for AWS Lambda compatibility via AWS SAM CLI and AWS Lambda Powertools.

---

## 2. Five Problems Addressed

| # | Problem in Real-World Winter Drives | How Blanket Run – Warm Chain Solves It |
|---|---|---|
| 1 | **Manual matching** between donors and shelters via spreadsheets/chats | Centralized open shelter requirements board sorted automatically by **Final Urgency** (DESC) and **Needed-By Date** (ASC). |
| 2 | **Multiple shelters promised the same inventory** | Atomic conditional updates on `inventory_lots` (`available_qty >= qty`) plus strict reservation state tracking. |
| 3 | **Unreliable delivery confirmation** ("dropped it off at the gate") | **Two-Party Proof of Custody**: single-use 6-digit OTP (15 min TTL, 5-attempt lock) + blind physical count + mandatory donor acknowledgement. |
| 4 | **Missing goods silently ignored** | Explicit `Unaccounted` state, automatic investigations for shortfalls/zero-receipts/over-receipts/disputes, and admin-only `Lost` resolution requiring ≥20-character evidence. |
| 5 | **No accountability trail** for inventory movements | **Honest Ledger**: append-only, sequentially numbered, SHA-256 hash-chained event log plus a non-mutating reconciliation job. |

---

## 3. User Roles & Permissions Summary

| Role | Primary Responsibilities | Key Guardrails |
|---|---|---|
| **Donor** | Register account & profile; manage collection points; register blanket/jacket inventory lots; withdraw unreserved stock; browse verified shelter requirements; reserve & dispatch stock; generate one-time OTPs; independently Agree/Dispute shelter counts. | Must be `VERIFIED` to reserve/dispatch stock (configurable via `system_settings.require_donor_verification`, default `true`). Can only act on their own lots, collection points, reservations, and handovers. |
| **Shelter** | Register account & profile (with address & lat/lon); post and update blanket/jacket requirements with declared urgency; view urgency badge & weather reason; physically count received goods; enter OTP + received count. | **Only `VERIFIED` shelters can receive donations.** Cannot lower inventory automatically by editing requirements. Entering OTP + count moves zero inventory. |
| **Admin** | Verify or reject donors and shelters; monitor shelter forecasts, urgency levels, and stale weather alerts; review 24h SLA overdue handovers; unlock/authorize reset for locked OTPs; claim and resolve investigations; run/inspect ledger integrity & reconciliation reports. | Only Admin can mark missing goods as `Lost` (must transition through `Unaccounted` with evidence note ≥ 20 chars). Cannot edit or delete ledger entries through any API. |

---

## 4. The Three Core Features

### Feature A — Cold-Night Trigger
- Evaluates each verified shelter's forecast minimum temperature (free **Open-Meteo** API with a deterministic **local mock fixture adapter** for offline testing/demos).
- Thresholds: `≤ 4°C` Critical · `> 4°C to 8°C` High · `> 8°C to 12°C` Medium · `> 12°C` Low.
- `final_urgency = max(shelter_declared_urgency, weather_urgency)` — weather **never** lowers declared urgency.
- Escalation is **immediate**; de-escalation requires **two consecutive forecasts agreeing** on the lower level.
- API failures preserve last known urgency; a **stale notice** appears after **6 hours** without a successful reading.
- Full specification: [09_COLD_NIGHT_TRIGGER_DESIGN.md](09_COLD_NIGHT_TRIGGER_DESIGN.md).

### Feature B — Two-Party Proof of Custody
- Reserve → Dispatch (undispatched qty returns to `Available`) → Generate 6-digit OTP (shown once, 15 min TTL, 5 failed attempts locks OTP) → Shelter submits OTP + physical count (**no inventory movement**) → Donor independently chooses **Agree** or **Dispute**.
- Perfect match → `Delivered`. Agreed shortfall → `Delivered` + `Unaccounted` (+ auto-opened investigation). Zero received → always investigated. Over-receipt → automatically `DISPUTED` (donor cannot click Agree).
- 24h SLA overdue flags notify Admin; **never** auto-confirm.
- Idempotency keys prevent duplicate stock movements on retried requests.
- Full specification: [07_HANDOVER_AND_OTP_WORKFLOW.md](07_HANDOVER_AND_OTP_WORKFLOW.md).

### Feature C — Honest Ledger
- Append-only, immutable collection `ledger_entries` with strictly sequential `entry_number` and SHA-256 `prev_hash` → `entry_hash` linking.
- Tracks 7 mutually exclusive inventory states satisfying the conservation invariant:
  `total_registered_qty = available + reserved + in_transit + delivered + unaccounted + withdrawn + lost`
- Scheduled reconciliation checks balance equation, ledger replay, hash-chain integrity, and cross-collection consistency — **reports discrepancies only, never silently repairs**.
- Full specification: [08_HONEST_LEDGER_DESIGN.md](08_HONEST_LEDGER_DESIGN.md).

---

## 5. Technology Stack

| Layer | Technology | Rationale |
|---|---|---|
| Frontend | React.js, JavaScript (ES6+), HTML5, CSS3 (Vite recommended) | Fast local dev server, zero build complexity, clean SPA routing. |
| Backend API | Python 3.11+, FastAPI, Pydantic v2, Uvicorn | Strong schema validation, auto-generated OpenAPI docs (`/docs`), async/sync flexibility. |
| Serverless Structure | AWS SAM CLI (`template.yaml`), Mangum adapter, AWS Lambda Powertools for Python | Defines real Lambda handlers & scheduled rules validated locally without AWS or Docker. |
| Database | MongoDB Community Server (local) + MongoDB Compass | Matches project spec; Compass gives instant visual inspection for hackathon demos. |
| HTTP / Scheduling | `httpx` (Open-Meteo), `APScheduler` (or CLI runner locally) | Free, zero-dependency external weather calls and local cron simulation. |
| Auth / Crypto | PyJWT (HS256), `pwdlib`/`argon2-cffi` (or `bcrypt`), Python `secrets` + `hashlib` + `hmac` | Industry-standard password hashing, stateless JWT RBAC, CSPRNG OTPs, SHA-256 ledger chain. |
| Testing | Pytest, `pytest-asyncio`, HTTPX `TestClient` (and optional Vitest/RTL for frontend smoke tests) | Fast deterministic unit, concurrency, and integration testing. |
| Collaboration | Git, GitHub (PR workflow, branch protection), Antigravity | Clean 4-member parallel development without merge conflicts. |

---

## 6. Explicitly Excluded Scope (v1 Non-Goals)

To keep the hackathon MVP sharp and deliverable by four students, the following are **strictly excluded**:
- AI assistants / chatbots inside the application
- Volunteer driver management or pickup claiming
- Route planning or turn-by-turn logistics
- Maps / geospatial map widgets (plain text address + numeric `latitude`/`longitude` only)
- Blockchain / smart contracts (the Honest Ledger uses standard cryptographic SHA-256 hash chaining in MongoDB)
- Payment systems / monetary donations
- Machine learning / predictive demand models
- WhatsApp / SMS / paid email notification gateways (OTP is displayed once in the UI; alerts appear in-app)
- Multi-language / i18n support (English only)

---

## 7. Known Discrepancy Check: Existing `README.md` vs. Current Spec

During workspace inspection, the existing root [README.md](../README.md) was found to contain an earlier 1-sentence concept description:
> *"A cloud-based donation management platform that connects blanket and jacket collection points with nearby shelters, enabling volunteers to claim pickups, track inventory, and coordinate deliveries efficiently using AWS Amplify, Lambda, and DynamoDB."*

### Explicit Resolution
| Item | Existing `README.md` | Authoritative Spec (This Architecture) | Decision |
|---|---|---|---|
| Volunteer pickup claiming | Included | Explicitly excluded | **Removed** — donor-to-shelter direct custody flow only. |
| Database | DynamoDB | MongoDB Community Server | **MongoDB** — never replaced with DynamoDB. |
| Frontend hosting | AWS Amplify | Local React dev server (future static hosting optional) | **Local React SPA** — no AWS account required. |
| Cloud deployment | Implied cloud-hosted | Local-first + AWS SAM validation blueprint | **Not deployed to AWS** in MVP; documented honestly. |
| Existing `README.md` file | Untouched | Do not overwrite existing files | Left untouched for now; team should update `README.md` during Phase 1 setup. |

---

## 8. Key Architectural Decisions Log (Resolving Ambiguities Upfront)

| ID | Ambiguity / Tension | Explicit Architectural Decision |
|---|---|---|
| **ADR-001** | Standalone MongoDB does not support multi-document transactions. | Core oversell protection uses **single-document atomic conditional `find_one_and_update`**. Local dev/demo **recommends** single-node replica set (`mongod --replSet rs0`, zero Docker) for full multi-document ACID transactions across business docs + `ledger_entries`. Both modes are supported and documented in [03_DATABASE_SCHEMA.md](03_DATABASE_SCHEMA.md). |
| **ADR-002** | `sam local` requires Docker Desktop, which is disallowed. | AWS SAM CLI is used for **template definition, `sam validate --lint`, and native Python `sam build`** (no `--use-container`). Local execution uses `uvicorn` + local scheduler runner. See [13_AWS_SAM_INTEGRATION.md](13_AWS_SAM_INTEGRATION.md). |
| **ADR-003** | Should unverified donors be allowed to reserve/dispatch? | Both donors and shelters start `PENDING`. Unverified shelters can **never** receive donations. Donors must also be `VERIFIED` before reserving/dispatching when `require_donor_verification = true` (default). |
| **ADR-004** | Can a shelter lower `requested_qty` below already-reserved/in-transit qty? | Yes, with a floor of `0` (never silently modifying reservations/inventory). The system sets `over_allocated = true` and `remaining_needed_qty = max(0, requested_qty - (reserved + in_transit + delivered))`, alerting donor/admin without mutating stock. |
| **ADR-005** | What happens when `received_qty == 0` and donor clicks Agree? | Goods move `in_transit → unaccounted` (never dropped), ledger appends `SHORTFALL_RECORDED`, and an investigation (`ZERO_RECEIVED`) opens automatically. If donor clicks Dispute, goods stay frozen in `in_transit` and investigation (`DISPUTED_ZERO_RECEIVED`) opens. |
| **ADR-006** | What happens on Over-Receipt (`received_qty > dispatched_qty`)? | OTP is consumed, **zero inventory moves**, handover immediately enters `DISPUTED` (`OVER_RECEIPT`), an investigation opens automatically, and Donor **cannot** click Agree (would break the lot balance equation). |
| **ADR-007** | What if an OTP expires vs. locks after 5 failed attempts? | **Expired**: Donor can regenerate directly (up to 5 regenerations; old OTP becomes `SUPERSEDED`). **Locked**: Logged as a security event; **Admin must unlock/authorize reset** before a new OTP can be generated (prevents brute-force reset cycling). |
| **ADR-008** | "Missing goods must become Unaccounted before Admin marks them Lost." | If Admin resolves a `DISPUTED` handover still sitting in `in_transit` by marking some units `confirmed_lost`, the resolver executes **two sequential ledger entries**: first `in_transit → unaccounted` (`SHORTFALL_RECORDED`), then `unaccounted → lost` (`DISCREPANCY_RESOLVED`). |
| **ADR-009** | "Lowering urgency requires two consecutive forecasts agreeing." | Exact match rule: `candidate_urgency == pending_lower_urgency` lowers urgency. A different lower reading resets `pending_lower_urgency = candidate` and `consecutive_lower_count = 1`. (Conservative alternative noted in [09_COLD_NIGHT_TRIGGER_DESIGN.md](09_COLD_NIGHT_TRIGGER_DESIGN.md).) |
| **ADR-010** | Free weather API without API keys or paid plans. | Use **Open-Meteo** (`https://api.open-meteo.com/v1/forecast`) as primary adapter plus a **Local Mock Fixture Adapter** (`WEATHER_PROVIDER=mock`) for offline Pytest and deterministic hackathon demos. |
| **ADR-011** | `returned_to_donor` destination state during investigation resolution. | Moves back to `available` on the same `inventory_lot` so balance holds cleanly. If damaged/unusable, the donor subsequently uses the standard `Withdraw` action (`available → withdrawn`). |
| **ADR-012** | Idempotency storage without bloating core schema. | Mutating critical endpoints require an `Idempotency-Key` header (UUID). Stored in `reservations.idempotency_key` / `handovers.idempotency_keys` (unique sparse indexes) plus an optional `idempotency_keys` collection documented in [03_DATABASE_SCHEMA.md](03_DATABASE_SCHEMA.md) for cross-endpoint replay caching. |

---

## 9. Documentation Index

| File | Description |
|---|---|
| [01_PROJECT_OVERVIEW.md](01_PROJECT_OVERVIEW.md) | Vision, 5 problems, roles, stack, exclusions, ADRs, README discrepancy |
| [02_SYSTEM_ARCHITECTURE.md](02_SYSTEM_ARCHITECTURE.md) | Layered architecture, local vs. SAM vs. future cloud, module boundaries |
| [03_DATABASE_SCHEMA.md](03_DATABASE_SCHEMA.md) | All 13 MongoDB collections, indexes, atomic updates, transaction strategy |
| [04_API_SPECIFICATION.md](04_API_SPECIFICATION.md) | Complete REST API contract, auth, errors, pagination, idempotency |
| [05_USER_FLOWS.md](05_USER_FLOWS.md) | End-to-end journeys for Donor, Shelter, and Admin + edge cases |
| [06_INVENTORY_STATE_MACHINE.md](06_INVENTORY_STATE_MACHINE.md) | All 7 inventory states, transition matrix, balance invariant proofs |
| [07_HANDOVER_AND_OTP_WORKFLOW.md](07_HANDOVER_AND_OTP_WORKFLOW.md) | 10-step custody flow, OTP crypto/locking, outcome matrix, 24h SLA |
| [08_HONEST_LEDGER_DESIGN.md](08_HONEST_LEDGER_DESIGN.md) | Immutable ledger, hash chaining, event schemas, reconciliation job |
| [09_COLD_NIGHT_TRIGGER_DESIGN.md](09_COLD_NIGHT_TRIGGER_DESIGN.md) | Weather adapters, thresholds, hysteresis, failure & stale handling |
| [10_TEAM_TASK_ALLOCATION.md](10_TEAM_TASK_ALLOCATION.md) | Equal 25% × 4 module ownership across stack + viva prep topics |
| [11_GITHUB_COLLABORATION.md](11_GITHUB_COLLABORATION.md) | Folder structure, branching, PR rules, contract-first integration |
| [12_TESTING_STRATEGY.md](12_TESTING_STRATEGY.md) | Pytest pyramid, concurrency/race tests, OTP/ledger/weather tests |
| [13_AWS_SAM_INTEGRATION.md](13_AWS_SAM_INTEGRATION.md) | `template.yaml` blueprint, Powertools, Docker-free validation |
| [14_DEVELOPMENT_ROADMAP.md](14_DEVELOPMENT_ROADMAP.md) | Hackathon phases, milestones, integration checkpoints, demo script |

### Diagrams (`architecture/diagrams/`)
- [system_architecture.mmd](diagrams/system_architecture.mmd)
- [inventory_state_machine.mmd](diagrams/inventory_state_machine.mmd)
- [handover_workflow.mmd](diagrams/handover_workflow.mmd)
- [end_to_end_flow.mmd](diagrams/end_to_end_flow.mmd)
