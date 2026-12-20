# 02 — System Architecture

> **Core Principle:** Build a clean, modular Python business core that runs **100% locally** via FastAPI + Uvicorn + MongoDB Community Server, while packaging thin AWS Lambda-compatible handler wrappers (instrumented with **AWS Lambda Powertools**) validated statically via **AWS SAM CLI**.

---

## 1. Architecture Diagram

Reference Mermaid file: [diagrams/system_architecture.mmd](diagrams/system_architecture.mmd)

```mermaid
flowchart TB
    subgraph Client["Local Browser"]
        UI["React.js SPA (Vite dev server)\nDonor | Shelter | Admin Views"]
    end

    subgraph Local["Local Execution Environment (Active in Hackathon Demo)"]
        API["FastAPI Layer (Uvicorn)\nJWT Auth | RBAC | Pydantic v2 | Idempotency"]
        subgraph Core["Shared Python Business Modules"]
            M1["M1: Identity & Verification"]
            M2["M2: Donation & Inventory"]
            M3["M3: Shelter Requests & Cold-Night Trigger"]
            M4["M4: Handover, OTP & Honest Ledger"]
        end
        PT["AWS Lambda Powertools\nLogger | Tracer (disabled locally) | Metrics"]
        Sched["Local Task Runner\n(APScheduler / CLI Scripts)"]
        WA["Weather Adapter\n(Open-Meteo | Mock Fixture)"]
        DB[("MongoDB Community Server\n13 Collections + Indexes\n(Compass for inspection)")]
    end

    subgraph SAM["AWS SAM Blueprint (Validated Locally via sam validate / sam build)"]
        TPL["template.yaml"]
        H1["api_handler (Mangum + FastAPI)"]
        H2["weather_trigger_handler"]
        H3["reconciliation_handler"]
        H4["sla_monitor_handler"]
    end

    subgraph Future["Future Cloud-Only Services (NOT Deployed in MVP)"]
        APIGW["API Gateway HTTP API"]
        EB["EventBridge Rules"]
        SM["Secrets Manager / SSM"]
        CW["CloudWatch / X-Ray"]
        Atlas["MongoDB Atlas (Replica Set)"]
    end

    UI -- "HTTP REST /api/v1/* + Bearer JWT" --> API
    API --> PT
    API --> M1 & M2 & M3 & M4
    M1 & M2 & M3 & M4 --> DB
    M2 -. "LedgerService.append_event()" .-> M4
    M3 -. "LedgerService.append_event()" .-> M4
    M3 --> WA
    Sched --> M3 & M4

    TPL -. "defines" .-> H1 & H2 & H3 & H4
    H1 -. "wraps" .-> API
    H2 -. "calls" .-> M3
    H3 -. "calls" .-> M4
    H4 -. "calls" .-> M4
    APIGW -.-> H1
    EB -.-> H2 & H3 & H4
    H1 -.-> SM & CW & Atlas
```

---

## 2. Execution Reality Matrix (Honest Cloud Boundary)

To avoid any false claim about AWS deployment, every component is explicitly classified below:

| Component | Executes Locally Today? | Defined in AWS SAM `template.yaml`? | Requires AWS Account / Cloud Services to Deploy? |
|---|---|---|---|
| React.js Frontend (`frontend/`) | **Yes** (`npm run dev` on `localhost:5173`) | No (future S3/CloudFront/Amplify) | Yes, only for public hosting |
| FastAPI API Layer (`backend/app/main.py`) | **Yes** (`uvicorn` on `localhost:8000`) | Yes (wrapped by `api_handler.py` via Mangum) | Yes, for API Gateway + Lambda runtime |
| Python Business Modules (`modules/*`) | **Yes** (pure Python, framework-agnostic) | Indirectly (imported by Lambda handlers) | No — portable to any Python 3.11+ host |
| AWS Lambda Powertools (`Logger`, `Metrics`, `Tracer`) | **Yes** (emits structured JSON logs locally; Tracer is no-op when `POWERTOOLS_TRACE_DISABLED=1`) | Yes (configured via env vars & IAM policy in SAM) | Yes, only for X-Ray / CloudWatch EMF ingestion |
| MongoDB Community Server | **Yes** (`localhost:27017`, single-node `rs0` recommended) | Connection string injected via env var parameter | Yes, for hosted replica set (e.g., MongoDB Atlas) |
| MongoDB Compass | **Yes** (desktop GUI) | N/A | No |
| Open-Meteo Weather API | **Yes** (free HTTPS, no key) or Local Mock Adapter | Yes (outbound HTTPS env var config) | No (NAT/internet required in VPC if Lambda uses VPC) |
| Scheduled Weather Trigger Job | **Yes** (APScheduler / `python -m app.jobs.weather_trigger`) | Yes (`weather_trigger_handler` + Schedule event) | Yes (EventBridge Scheduler in AWS) |
| Scheduled Reconciliation Job | **Yes** (APScheduler / `python -m app.jobs.reconciliation`) | Yes (`reconciliation_handler` + Schedule event) | Yes (EventBridge Scheduler in AWS) |
| 24h SLA Overdue Monitor Job | **Yes** (APScheduler / `python -m app.jobs.sla_monitor`) | Yes (`sla_monitor_handler` + Schedule event) | Yes (EventBridge Scheduler in AWS) |
| `sam validate --lint` & `sam build` | **Yes** (no Docker, no AWS account) | Reads `template.yaml` | No |
| `sam local invoke` / `sam local start-api` | **No** (requires Docker Desktop) | N/A | N/A — explicitly NOT used in local workflow |
| Secrets Manager / API Gateway / CloudWatch / EventBridge | **No** (simulated locally via `.env`, Uvicorn, console logs, APScheduler) | Referenced/defined in blueprint | Yes |

> **Important Statement for Evaluators:** Running FastAPI locally via Uvicorn and validating `template.yaml` via `sam validate --lint` demonstrates serverless-ready architecture and real AWS SAM + Lambda Powertools usage **without** deploying to AWS.

---

## 3. Architectural Style: Modular Monolith with Serverless Adapters

Why a **Modular Monolith** instead of microservices for a 4-student hackathon?
- Single repository, single FastAPI process locally, single MongoDB database → zero network hops, simple debugging, atomic local transactions.
- Strict **internal module boundaries** (router → service → repository → schema) let each student work independently inside their own folder without merge conflicts.
- Thin **Lambda handler adapters** (`backend/handlers/`) wrap the exact same service layer, so moving to Lambda later requires zero business-logic rewrites.

### Layering Rules (Dependency Direction)

```text
React UI (features/<module>/)
        │  HTTP JSON (/api/v1/...)
        ▼
FastAPI Routers (app/modules/<module>/router.py)     ◄── Thin: auth deps, validation, HTTP status mapping
        │  Pydantic DTOs + CurrentUser context
        ▼
Domain Services (app/modules/<module>/service.py)    ◄── Business rules, state transitions, invariants, Powertools logs
        │  Calls cross-module interfaces ONLY via service contracts (never another module's repo!)
        ▼
Repositories (app/modules/<module>/repository.py)    ◄── PyMongo queries, atomic updates, index specs
        │
        ▼
MongoDB Community Server
```

**Hard Architectural Rules:**
1. **Routers never touch PyMongo directly.**
2. **A module never imports another module's `repository.py`.** Cross-module reads/writes go through the owning module's `service.py` public interface (e.g., `InventoryService` calls `IdentityService.assert_shelter_verified(...)` and `LedgerService.append_event(...)`).
3. **Lambda handlers contain zero business logic.** They parse the AWS event, attach Powertools logger/correlation context, call the service/job function, and return the response dict.
4. **Database timestamps are always UTC ISO-8601 (`datetime.now(timezone.utc)`).** Conversion to local timezone (IST) happens only in the React frontend.
5. **Quantities are always non-negative integers (`int >= 0`).** No floats for blankets or jackets.

---

## 4. Planned Repository Layout (Reference Only — Not Yet Created)

This structure isolates each of the four team members cleanly:

```text
Blanket-Run/
├── architecture/                     # <-- THIS documentation suite (created now)
│   ├── 01_PROJECT_OVERVIEW.md ... 14_DEVELOPMENT_ROADMAP.md
│   └── diagrams/*.mmd
├── backend/                          # <-- Future Python backend (NOT created yet)
│   ├── template.yaml                 # AWS SAM template (validated with sam validate --lint)
│   ├── requirements.txt              # Runtime dependencies (FastAPI, PyMongo, Powertools, httpx, etc.)
│   ├── requirements-dev.txt          # Pytest, ruff, etc.
│   ├── app/
│   │   ├── main.py                   # FastAPI app factory, middleware, router registration
│   │   ├── core/                     # Shared infrastructure (agreed Day 1, rarely edited)
│   │   │   ├── config.py             # Pydantic BaseSettings (.env loader)
│   │   │   ├── database.py           # MongoClient singleton, replica-set detection, transaction helper
│   │   │   ├── security.py           # JWT encode/decode, password hashing, HMAC OTP helpers
│   │   │   ├── powertools.py         # Configured Logger, Tracer, Metrics singletons
│   │   │   ├── errors.py             # Standard AppError hierarchy & FastAPI exception handlers
│   │   │   ├── idempotency.py        # Idempotency-Key extraction & replay helper
│   │   │   └── indexes.py            # Startup index creation runner aggregating all modules
│   │   ├── modules/
│   │   │   ├── identity/             # MEMBER 1: router, service, repository, schemas, constants
│   │   │   ├── inventory/            # MEMBER 2: router, service, repository, schemas, constants
│   │   │   ├── shelter_requests/     # MEMBER 3: router, service, repository, schemas, weather_adapter
│   │   │   └── custody_ledger/       # MEMBER 4: router, service, repository, schemas, otp, ledger, reconciliation
│   │   └── jobs/                     # Runnable both locally (CLI/APScheduler) & from Lambda handlers
│   │       ├── scheduler.py          # Local APScheduler bootstrap (dev only)
│   │       ├── weather_trigger.py    # Calls M3 weather refresh job
│   │       ├── reconciliation.py     # Calls M4 ledger reconciliation job
│   │       └── sla_monitor.py        # Calls M4 24h overdue SLA check job
│   ├── handlers/                     # AWS Lambda-compatible entry points (Powertools-instrumented)
│   │   ├── api_handler.py            # Mangum(app) + Powertools Logger/Metrics
│   │   ├── weather_trigger_handler.py
│   │   ├── reconciliation_handler.py
│   │   └── sla_monitor_handler.py
│   ├── scripts/
│   │   └── seed_demo_data.py         # Idempotent demo seed script (verified shelters, donor, lots, weather fixtures)
│   └── tests/
│       ├── conftest.py               # Shared test DB fixtures, client, auth helpers
│       ├── test_identity/            # MEMBER 1
│       ├── test_inventory/           # MEMBER 2
│       ├── test_shelter_requests/    # MEMBER 3
│       └── test_custody_ledger/      # MEMBER 4
└── frontend/                         # <-- Future React SPA (NOT created yet)
    ├── package.json
    └── src/
        ├── App.jsx                   # Route wiring & role-protected routes
        ├── api/client.js             # Shared fetch/axios wrapper (JWT attach, error normalization, Idempotency-Key)
        ├── components/               # Shared UI primitives (Badge, Table, Modal, AlertBanner, Navbar)
        └── features/
            ├── identity/             # MEMBER 1 pages (Login, Register, Profiles, Admin Verification)
            ├── inventory/            # MEMBER 2 pages (Collection Points, Lots, Reservations, Stock Balance)
            ├── shelter_requests/     # MEMBER 3 pages (Requests, Needs Board, Urgency Panel, Weather Admin)
            └── custody_ledger/       # MEMBER 4 pages (Dispatch, OTP, Shelter Count, Donor Ack, Ledger, Investigations)
```

---

## 5. Cross-Cutting Concerns

### 5.1 Request Lifecycle & Correlation IDs
1. Client sends HTTP request (optionally with `X-Correlation-ID` and, on state-changing mutations, `Idempotency-Key`).
2. Middleware generates a UUID `correlation_id` if absent, binds it to AWS Lambda Powertools `Logger.append_keys(correlation_id=...)`, and returns `X-Correlation-ID` in the response header.
3. Pydantic v2 validates request payload **before** touching the database or OTP attempt counters.
4. Auth dependency verifies Bearer JWT, checks `user.is_active`, injects `CurrentUser(user_id, role, email, profile_id, verification_status)`.
5. Role & ownership guard enforces RBAC (e.g., `require_role("ADMIN")`, donor owns `lot.donor_id`).
6. Service executes domain rules + atomic DB updates + Powertools structured log + optional `LedgerService.append_event()`.
7. Global exception handlers convert all `AppError`, validation, and unexpected exceptions into a uniform JSON error envelope (never leaking stack traces, password hashes, or OTP values).

### 5.2 Configuration & Environment Variables (Local `.env`)

| Variable | Example Local Value | Purpose |
|---|---|---|
| `APP_ENV` | `local` | Controls debug logging and scheduler enablement |
| `MONGODB_URI` | `mongodb://localhost:27017/?replicaSet=rs0` | Local MongoDB Community Server URI (omit `?replicaSet=rs0` only if standalone) |
| `MONGODB_DB_NAME` | `blanket_run` | Database name |
| `MONGODB_TRANSACTIONS_ENABLED` | `auto` (`auto` / `true` / `false`) | Auto-detects replica set via `hello` command; falls back to standalone mode if needed |
| `JWT_SECRET_KEY` | *(dev random 64-hex)* | Signs HS256 JWT access tokens |
| `JWT_EXPIRE_MINUTES` | `480` (8h for demo convenience) | Access token TTL |
| `OTP_SECRET_KEY` | *(dev random 64-hex)* | Server-side pepper for HMAC-SHA256 OTP hashing |
| `OTP_TTL_MINUTES` | `15` | OTP expiry window |
| `OTP_MAX_ATTEMPTS` | `5` | Lock threshold |
| `WEATHER_PROVIDER` | `open_meteo` or `mock` | Switches live Open-Meteo vs. deterministic local fixture |
| `WEATHER_STALE_HOURS` | `6` | Age after which shelter weather is flagged stale |
| `WEATHER_REFRESH_INTERVAL_MINUTES` | `180` (3h) | Local APScheduler interval |
| `RECONCILIATION_INTERVAL_MINUTES` | `60` | Local reconciliation run interval |
| `SLA_OVERDUE_HOURS` | `24` | Overdue threshold for shelter count & donor acknowledgement |
| `ENABLE_LOCAL_SCHEDULER` | `true` (API server) / `false` (Pytest/Lambda) | Prevents duplicate schedulers in tests or Lambda |
| `POWERTOOLS_SERVICE_NAME` | `blanket-run-api` | Structured log service tag |
| `POWERTOOLS_TRACE_DISABLED` | `1` (locally) | Disables AWS X-Ray calls outside AWS |
| `LOG_LEVEL` | `INFO` | Powertools log verbosity |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed React dev origin |

### 5.3 Internal Cross-Module Service Contracts

To let all four students build in parallel from Day 1, these narrow Python interfaces are frozen first:

| Provider | Method Signature | Consumers | Behavior |
|---|---|---|---|
| **M1 (`IdentityService`)** | `get_shelter_verified_or_raise(shelter_id) -> ShelterSummary` | M2, M3, M4 | Raises `403 SHELTER_NOT_VERIFIED` or `404` |
| **M1 (`IdentityService`)** | `get_donor_verified_or_raise(donor_id) -> DonorSummary` | M2, M4 | Checks `verification_status == VERIFIED` if `require_donor_verification` enabled |
| **M1 (`IdentityService`)** | `get_all_verified_shelters() -> list[ShelterLocation]` | M3 | Used by Cold-Night Trigger weather refresh job |
| **M2 (`InventoryService`)** | `apply_dispatch_transition(session, lot_id, reserved_qty, dispatched_qty)` | M4 | Atomic `reserved -= reserved_qty`, `in_transit += dispatched_qty`, `available += undispatched` |
| **M2 (`InventoryService`)** | `apply_custody_transition(session, lot_id, deltas: dict[str, int])` | M4 | Atomic delta update enforcing non-negative states and invariant preservation |
| **M3 (`RequestService`)** | `sync_request_counters(session, request_id, delta_reserved, delta_in_transit, delta_delivered)` | M2, M4 | Updates `shelter_requests` progress counters without touching inventory |
| **M3 (`RequestService`)** | `get_urgency_for_shelter(shelter_id) -> UrgencySnapshot` | M2, Admin | Returns current `final_urgency`, `reason`, `is_stale`, `last_successful_at` |
| **M4 (`LedgerService`)** | `append_event(session, event_type, actor, entity_refs, lot_id, qty_deltas, metadata) -> LedgerEntry` | M1 (optional), M2, M3, M4 | Assigns next `entry_number`, computes SHA-256 hash link, inserts append-only record |

> **Parallel-Dev Tip:** Each module ships a tiny in-memory fake/stub implementing its provider methods during Phase 1 so M2/M3/M4 can write and run tests before M1 is finished.

---

## 6. Security Baseline (Local & Cloud-Ready)

- **Passwords:** Hashed with `argon2id` (or `bcrypt` cost ≥ 12). Never logged or returned in API responses.
- **JWT:** HS256 with `sub` (`user_id`), `role`, `iat`, `exp`, `jti`. Frontend keeps token in memory or `sessionStorage` (documented tradeoff vs HttpOnly cookies for localhost cross-port SPA).
- **OTP:** Generated via `secrets.randbelow(1_000_000)` zero-padded to 6 digits. Stored **only** as `HMAC-SHA256(OTP_SECRET_KEY, salt + ":" + otp_code)`. Never written to logs, ledger metadata, or API responses after initial generation. Compared with `hmac.compare_digest`.
- **RBAC & Object Ownership:** Every route checks **both** role AND resource ownership (`donor_id == current_user.profile_id` or `shelter_id == current_user.profile_id`) to prevent IDOR attacks.
- **MongoDB Least Privilege:** Documented recommendation to create an app DB role granting `find` + `insert` ONLY (no `update`/`remove`) on `ledger_entries`.
- **No Sensitive Data in Errors:** Generic 500 JSON message + `correlation_id` for unexpected errors; full details stay in Powertools server logs.
