# 03 — Database Schema (MongoDB Community Server)

> **Database:** MongoDB Community Server (6.0+ / 7.0+ / 8.0+) · Inspected visually via **MongoDB Compass**
> **ID Strategy:** Use MongoDB `ObjectId` for internal `_id` OR UUID/prefixed string IDs — **Decision:** Use **UUIDv4 strings** (`"lot_..."` / standard UUID strings, or native `ObjectId` serialized as string). To keep Compass inspection, ledger canonical JSON hashing, and Pytest assertions dead simple across all 4 students, **this architecture uses native string IDs with readable prefixes** (e.g., `usr_<uuid>`, `shl_<uuid>`, `dnr_<uuid>`, `lot_<uuid>`, `res_<uuid>`, `hnd_<uuid>`, `inv_<uuid>`, `ldg_<uuid>`) stored directly in `_id`.
> **Timestamps:** BSON `Date` (UTC) in MongoDB; serialized as ISO-8601 `Z` strings in API & canonical ledger hash payloads.

---

## 1. Collection Inventory (13 Core Collections)

| # | Collection | Owner | Purpose |
|---|---|---|---|
| 1 | `users` | M1 | Auth accounts, password hashes, roles, active flag |
| 2 | `shelters` | M1 (profile/verify) · M3 (urgency state) | Shelter profiles, coordinates, verification, current Cold-Night Trigger urgency state |
| 3 | `donors` | M1 | Donor profiles, organization info, verification status |
| 4 | `collection_points` | M2 | Physical pickup/storage addresses managed by donors |
| 5 | `inventory_lots` | M2 | Blanket/jacket stock lots and the **7 inventory state counters** |
| 6 | `shelter_requests` | M3 | Open donation requirements posted by verified shelters |
| 7 | `reservations` | M2 | Stock reservations linking a lot to a verified shelter (and optional request) |
| 8 | `handovers` | M4 | Dispatch, shelter count, donor acknowledgement, and SLA tracking |
| 9 | `otp_records` | M4 | Salted HMAC-SHA256 hashed 6-digit OTPs, TTL, attempt counters, lock state |
| 10 | `ledger_entries` | M4 | **Append-only**, sequentially numbered, SHA-256 hash-chained event ledger |
| 11 | `investigations` | M4 | Discrepancy/dispute cases, admin claim, split resolution, ≥20-char evidence |
| 12 | `weather_records` | M3 | Immutable time-series log of every weather API/mock fetch attempt |
| 13 | `system_settings` | Shared (Admin) | App configuration, thresholds, `ledger_sequence` atomic counter, reconciliation status |

*Optional helper note (ADR-012):* If cross-endpoint HTTP response replay caching is added later, an optional 14th collection `idempotency_keys` (with TTL index of 24–72h) can be enabled alongside the inline unique sparse `idempotency_key` fields already built into `reservations` and `handovers`.

---

## 2. Detailed Collection Specifications

### 2.1 `users`
**Purpose:** Authentication identity and role authority for all three roles.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `usr_<uuid4>` |
| `email` | string | Yes | Lowercased, trimmed, valid email format, **unique** |
| `password_hash` | string | Yes | Argon2id (or bcrypt cost ≥ 12); never returned by API |
| `full_name` | string | Yes | 2–100 chars |
| `phone` | string | No | Optional display contact string (no SMS integration) |
| `role` | string | Yes | Enum: `DONOR`, `SHELTER`, `ADMIN` |
| `profile_id` | string \| null | No | References `donors._id` or `shelters._id` (`null` for `ADMIN` or before profile setup) |
| `is_active` | bool | Yes | Default `true`; inactive users cannot login or use tokens |
| `last_login_at` | Date \| null | No | Updated on login |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

**Indexes:**
- `{ email: 1 }` (`unique: true`)
- `{ role: 1, is_active: 1 }`

**Example Document:**
```json
{
  "_id": "usr_7f1b2c9a-3e4d-4c8b-9a1f-112233445566",
  "email": "asha.donor@example.org",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$...",
  "full_name": "Asha Menon",
  "phone": "+91-9800000001",
  "role": "DONOR",
  "profile_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "is_active": true,
  "last_login_at": "2026-12-20T05:30:00Z",
  "created_at": "2026-12-19T10:00:00Z",
  "updated_at": "2026-12-20T05:30:00Z"
}
```

---

### 2.2 `shelters`
**Purpose:** Shelter profile, location coordinates, admin verification state, and current **Cold-Night Trigger** urgency state (embedded read model for fast donor board sorting).

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `shl_<uuid4>` |
| `user_id` | string | Yes | Ref → `users._id` (unique) |
| `organization_name` | string | Yes | 3–150 chars |
| `registration_number` | string | Yes | Shelter/NGO registration ID |
| `contact_name` | string | Yes | 2–100 chars |
| `contact_phone` | string | Yes | 7–20 chars |
| `address_text` | string | Yes | Full postal address (plain text, no map) |
| `city` | string | Yes | 2–80 chars |
| `state` | string | Yes | 2–80 chars |
| `postal_code` | string | Yes | 4–12 chars |
| `latitude` | double | Yes | `-90.0` to `90.0` |
| `longitude` | double | Yes | `-180.0` to `180.0` |
| `capacity_beds` | int | No | `>= 0` |
| `verification_status` | string | Yes | Enum: `PENDING`, `VERIFIED`, `REJECTED` (default `PENDING`) |
| `verified_by` | string \| null | No | Ref → `users._id` (Admin) |
| `verified_at` | Date \| null | No | Set when approved |
| `rejection_reason` | string \| null | No | Required when `REJECTED` (min 10 chars) |
| `weather_state` | object | Yes | Embedded urgency state (see sub-fields below) |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

`weather_state` sub-document:
| Sub-field | Type | Rules |
|---|---|---|
| `current_weather_urgency` | string | Enum: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` (default `LOW` until first reading) |
| `last_forecast_min_temp_c` | double \| null | Latest successful minimum forecast temperature (°C) |
| `pending_lower_urgency` | string \| null | Candidate lower level awaiting 2nd consecutive agreeing forecast |
| `consecutive_lower_count` | int | `0` or `1` (resets to `0` once lowered or contradicted) |
| `consecutive_failures` | int | Count of failed API fetches in a row |
| `last_successful_at` | Date \| null | Used to compute `is_stale` (`>= 6h`) |
| `last_attempt_at` | Date \| null | Last fetch timestamp (success or failure) |
| `last_error` | string \| null | Last failure reason |
| `provider` | string \| null | `open_meteo` or `mock` |

**Indexes:**
- `{ user_id: 1 }` (`unique: true`)
- `{ verification_status: 1, "weather_state.current_weather_urgency": 1 }`
- `{ city: 1, verification_status: 1 }`

**Example Document:**
```json
{
  "_id": "shl_b2c3d4e5-0001-4000-8000-000000000001",
  "user_id": "usr_9a8b7c6d-1111-4000-8000-000000000002",
  "organization_name": "Northgate Winter Shelter",
  "registration_number": "NGO-DL-2021-0491",
  "contact_name": "Meera Nair",
  "contact_phone": "+91-9811112222",
  "address_text": "14 Station Road, Civil Lines",
  "city": "New Delhi",
  "state": "Delhi",
  "postal_code": "110054",
  "latitude": 28.6814,
  "longitude": 77.2219,
  "capacity_beds": 120,
  "verification_status": "VERIFIED",
  "verified_by": "usr_admin-0001",
  "verified_at": "2026-12-19T11:15:00Z",
  "rejection_reason": null,
  "weather_state": {
    "current_weather_urgency": "CRITICAL",
    "last_forecast_min_temp_c": 3.2,
    "pending_lower_urgency": null,
    "consecutive_lower_count": 0,
    "consecutive_failures": 0,
    "last_successful_at": "2026-12-20T03:00:00Z",
    "last_attempt_at": "2026-12-20T03:00:00Z",
    "last_error": null,
    "provider": "open_meteo"
  },
  "created_at": "2026-12-19T10:30:00Z",
  "updated_at": "2026-12-20T03:00:00Z"
}
```

---

### 2.3 `donors`
**Purpose:** Donor profile and verification state.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `dnr_<uuid4>` |
| `user_id` | string | Yes | Ref → `users._id` (unique) |
| `display_name` | string | Yes | Individual or org name (2–150 chars) |
| `donor_type` | string | Yes | Enum: `INDIVIDUAL`, `ORGANIZATION` |
| `organization_reg_no` | string \| null | No | Optional if `ORGANIZATION` |
| `contact_phone` | string | Yes | 7–20 chars |
| `city` | string | Yes | 2–80 chars |
| `verification_status` | string | Yes | Enum: `PENDING`, `VERIFIED`, `REJECTED` (default `PENDING`) |
| `verified_by` | string \| null | No | Ref → `users._id` |
| `verified_at` | Date \| null | No | UTC |
| `rejection_reason` | string \| null | No | Required if `REJECTED` |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

**Indexes:**
- `{ user_id: 1 }` (`unique: true`)
- `{ verification_status: 1 }`

**Example Document:**
```json
{
  "_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "user_id": "usr_7f1b2c9a-3e4d-4c8b-9a1f-112233445566",
  "display_name": "Warm Hearts College Drive",
  "donor_type": "ORGANIZATION",
  "organization_reg_no": "CLUB-2026-112",
  "contact_phone": "+91-9800000001",
  "city": "New Delhi",
  "verification_status": "VERIFIED",
  "verified_by": "usr_admin-0001",
  "verified_at": "2026-12-19T11:10:00Z",
  "rejection_reason": null,
  "created_at": "2026-12-19T10:05:00Z",
  "updated_at": "2026-12-19T11:10:00Z"
}
```

---

### 2.4 `collection_points`
**Purpose:** Physical locations where donors store/stage blankets and jackets before dispatch.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `cpt_<uuid4>` |
| `donor_id` | string | Yes | Ref → `donors._id` |
| `name` | string | Yes | 2–100 chars (e.g., "Hostel Block B Lobby") |
| `address_text` | string | Yes | Full address (plain text) |
| `city` | string | Yes | 2–80 chars |
| `state` | string | Yes | 2–80 chars |
| `postal_code` | string | Yes | 4–12 chars |
| `operating_hours` | string | No | Plain text (e.g., "09:00–20:00") |
| `contact_phone` | string | Yes | 7–20 chars |
| `is_active` | bool | Yes | Default `true`; cannot deactivate if linked lots have `reserved > 0` or `in_transit > 0` |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

**Indexes:**
- `{ donor_id: 1, is_active: 1 }`
- `{ city: 1, is_active: 1 }`

**Example Document:**
```json
{
  "_id": "cpt_33334444-0001-4000-8000-000000000001",
  "donor_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "name": "Engineering Block B Storage",
  "address_text": "Campus Gate 2, Ring Road",
  "city": "New Delhi",
  "state": "Delhi",
  "postal_code": "110016",
  "operating_hours": "10:00-19:00",
  "contact_phone": "+91-9800000001",
  "is_active": true,
  "created_at": "2026-12-19T12:00:00Z",
  "updated_at": "2026-12-19T12:00:00Z"
}
```

---

### 2.5 `inventory_lots` ⭐ *(Critical Concurrency Collection)*
**Purpose:** Single source of truth for registered blanket/jacket stock and its **7 mutually exclusive state counters**.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `lot_<uuid4>` |
| `donor_id` | string | Yes | Ref → `donors._id` |
| `collection_point_id` | string | Yes | Ref → `collection_points._id` |
| `item_type` | string | Yes | Enum: `BLANKET`, `JACKET` |
| `condition` | string | Yes | Enum: `NEW`, `CLEAN_USED` |
| `size_label` | string \| null | No | E.g., `ADULT_FREE`, `M`, `L`, `KIDS` |
| `description` | string | No | Max 300 chars |
| `total_registered_qty` | int | Yes | Immutable after creation; `>= 1` |
| `available_qty` | int | Yes | `>= 0` |
| `reserved_qty` | int | Yes | `>= 0` |
| `in_transit_qty` | int | Yes | `>= 0` |
| `delivered_qty` | int | Yes | `>= 0` |
| `unaccounted_qty` | int | Yes | `>= 0` |
| `withdrawn_qty` | int | Yes | `>= 0` |
| `lost_qty` | int | Yes | `>= 0` |
| `version` | int | Yes | Monotonic optimistic/audit counter (starts at `1`, `$inc: 1` on every update) |
| `status` | string | Yes | Derived summary: `OPEN` (available/reserved/in_transit/unaccounted > 0) or `CLOSED` (all units in delivered/withdrawn/lost) |
| `idempotency_key` | string \| null | No | Unique sparse index to prevent duplicate lot creation |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

**Conservation Invariant (Enforced on EVERY write + verified by Reconciliation):**
```text
total_registered_qty == available_qty + reserved_qty + in_transit_qty
                        + delivered_qty + unaccounted_qty + withdrawn_qty + lost_qty
```

**Optional MongoDB `$jsonSchema` validator:** Enforce all qty fields as `bsonType: "int"`, `minimum: 0`, and `total_registered_qty >= 1` directly inside MongoDB Compass/server.

**Indexes:**
- `{ donor_id: 1, status: 1, created_at: -1 }`
- `{ item_type: 1, available_qty: 1, status: 1 }`
- `{ collection_point_id: 1 }`
- `{ idempotency_key: 1 }` (`unique: true, sparse: true`)

**Example Document:**
```json
{
  "_id": "lot_55556666-0001-4000-8000-000000000001",
  "donor_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "collection_point_id": "cpt_33334444-0001-4000-8000-000000000001",
  "item_type": "BLANKET",
  "condition": "CLEAN_USED",
  "size_label": "ADULT_FREE",
  "description": "Heavy wool blankets packed in bundles of 10",
  "total_registered_qty": 50,
  "available_qty": 20,
  "reserved_qty": 10,
  "in_transit_qty": 15,
  "delivered_qty": 5,
  "unaccounted_qty": 0,
  "withdrawn_qty": 0,
  "lost_qty": 0,
  "version": 6,
  "status": "OPEN",
  "idempotency_key": "8e12b7c0-aaaa-4bbb-8ccc-000000000001",
  "created_at": "2026-12-19T12:15:00Z",
  "updated_at": "2026-12-20T04:10:00Z"
}
```

---

### 2.6 `shelter_requests`
**Purpose:** Open blanket/jacket requirements published by shelters, sorted for donors by `final_urgency_rank DESC, needed_by_date ASC`.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `req_<uuid4>` |
| `shelter_id` | string | Yes | Ref → `shelters._id` |
| `item_type` | string | Yes | Enum: `BLANKET`, `JACKET` |
| `requested_qty` | int | Yes | `>= 1` on creation; may be lowered later (floor `0`, **never mutates inventory**) |
| `reserved_qty` | int | Yes | Mirror counter (`>= 0`) updated via M3 service |
| `in_transit_qty` | int | Yes | Mirror counter (`>= 0`) updated via M3 service |
| `delivered_qty` | int | Yes | Mirror counter (`>= 0`) updated via M3 service |
| `remaining_needed_qty` | int | Yes | `max(0, requested_qty - (reserved_qty + in_transit_qty + delivered_qty))` |
| `over_allocated` | bool | Yes | `true` if `(reserved_qty + in_transit_qty + delivered_qty) > requested_qty` |
| `needed_by_date` | string | Yes | ISO date `YYYY-MM-DD` |
| `shelter_declared_urgency` | string | Yes | Enum: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `weather_urgency_snapshot` | string | Yes | Synced from `shelters.weather_state.current_weather_urgency` |
| `final_urgency` | string | Yes | `max(shelter_declared_urgency, weather_urgency_snapshot)` |
| `final_urgency_rank` | int | Yes | `LOW=1`, `MEDIUM=2`, `HIGH=3`, `CRITICAL=4` (for indexed sorting!) |
| `notes` | string | No | Max 500 chars |
| `status` | string | Yes | Enum: `OPEN`, `PARTIALLY_FULFILLED`, `FULFILLED`, `CANCELLED` |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

**Indexes:**
- `{ status: 1, final_urgency_rank: -1, needed_by_date: 1 }` *(Donor needs board sort)*
- `{ shelter_id: 1, status: 1 }`
- `{ item_type: 1, status: 1, final_urgency_rank: -1 }`

**Example Document:**
```json
{
  "_id": "req_77778888-0001-4000-8000-000000000001",
  "shelter_id": "shl_b2c3d4e5-0001-4000-8000-000000000001",
  "item_type": "BLANKET",
  "requested_qty": 40,
  "reserved_qty": 10,
  "in_transit_qty": 15,
  "delivered_qty": 5,
  "remaining_needed_qty": 10,
  "over_allocated": false,
  "needed_by_date": "2026-12-21",
  "shelter_declared_urgency": "MEDIUM",
  "weather_urgency_snapshot": "CRITICAL",
  "final_urgency": "CRITICAL",
  "final_urgency_rank": 4,
  "notes": "Urgent need for night sleepers in hall 2",
  "status": "PARTIALLY_FULFILLED",
  "created_at": "2026-12-19T14:00:00Z",
  "updated_at": "2026-12-20T04:10:00Z"
}
```

---

### 2.7 `reservations` ⭐ *(Critical Concurrency Collection)*
**Purpose:** Allocation record locking a specific quantity of an `inventory_lot` for a **verified** `shelter` (optionally tied to a `shelter_request`).

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `res_<uuid4>` |
| `lot_id` | string | Yes | Ref → `inventory_lots._id` |
| `donor_id` | string | Yes | Ref → `donors._id` (denormalized for ownership queries) |
| `shelter_id` | string | Yes | Ref → `shelters._id` (must be `VERIFIED`) |
| `shelter_request_id` | string \| null | No | Ref → `shelter_requests._id` (optional; verified to match `shelter_id` & `item_type`) |
| `item_type` | string | Yes | Copied from lot: `BLANKET` \| `JACKET` |
| `reserved_qty` | int | Yes | Initial reserved quantity (`>= 1`) |
| `dispatched_qty` | int | Yes | `0` until dispatched; `0 <= dispatched_qty <= reserved_qty` |
| `released_qty` | int | Yes | Undispatched qty returned to `Available` (`reserved_qty - dispatched_qty` upon dispatch or `reserved_qty` upon cancel) |
| `status` | string | Yes | Enum: `ACTIVE`, `DISPATCHED`, `CANCELLED` |
| `over_allocated_warning` | bool | Yes | Set `true` if linked request was later lowered below committed totals |
| `notes` | string | No | Max 300 chars |
| `idempotency_key` | string | Yes | Unique key preventing duplicate reservation creation |
| `cancelled_reason` | string \| null | No | Present if `CANCELLED` |
| `dispatched_at` | Date \| null | No | UTC |
| `cancelled_at` | Date \| null | No | UTC |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

**Indexes:**
- `{ idempotency_key: 1 }` (`unique: true`)
- `{ lot_id: 1, status: 1 }`
- `{ donor_id: 1, status: 1, created_at: -1 }`
- `{ shelter_id: 1, status: 1 }`
- `{ shelter_request_id: 1 }`

**Example Document:**
```json
{
  "_id": "res_99990000-0001-4000-8000-000000000001",
  "lot_id": "lot_55556666-0001-4000-8000-000000000001",
  "donor_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "shelter_id": "shl_b2c3d4e5-0001-4000-8000-000000000001",
  "shelter_request_id": "req_77778888-0001-4000-8000-000000000001",
  "item_type": "BLANKET",
  "reserved_qty": 18,
  "dispatched_qty": 15,
  "released_qty": 3,
  "status": "DISPATCHED",
  "over_allocated_warning": false,
  "notes": "Packed in 2 sacks",
  "idempotency_key": "d21a4b6c-1111-4222-8333-444455556666",
  "cancelled_reason": null,
  "dispatched_at": "2026-12-20T04:10:00Z",
  "cancelled_at": null,
  "created_at": "2026-12-20T03:45:00Z",
  "updated_at": "2026-12-20T04:10:00Z"
}
```

---

### 2.8 `handovers` ⭐ *(Critical Two-Party Custody Collection)*
**Purpose:** Tracks the complete custody lifecycle from dispatch through OTP verification, shelter count, donor acknowledgement, and SLA breach flags.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `hnd_<uuid4>` |
| `reservation_id` | string | Yes | Ref → `reservations._id` (**unique** — one handover per reservation) |
| `lot_id` | string | Yes | Ref → `inventory_lots._id` |
| `donor_id` | string | Yes | Ref → `donors._id` |
| `shelter_id` | string | Yes | Ref → `shelters._id` |
| `shelter_request_id` | string \| null | No | Ref → `shelter_requests._id` |
| `item_type` | string | Yes | `BLANKET` \| `JACKET` |
| `reserved_qty_snapshot` | int | Yes | Original reservation qty |
| `dispatched_qty` | int | Yes | Actual qty dispatched (`1 <= dispatched_qty <= reserved_qty_snapshot`) |
| `shelter_received_qty` | int \| null | No | `>= 0` once shelter submits valid OTP + count |
| `shelter_count_note` | string \| null | No | Optional shelter note (max 500 chars) |
| `shelter_counted_at` | Date \| null | No | UTC |
| `shelter_counted_by` | string \| null | No | Ref → `users._id` |
| `donor_decision` | string \| null | No | Enum: `AGREE`, `DISPUTE`, `null` |
| `donor_ack_note` | string \| null | No | Required when `DISPUTE` (min 10 chars recommended) |
| `donor_acked_at` | Date \| null | No | UTC |
| `donor_acked_by` | string \| null | No | Ref → `users._id` |
| `confirmed_delivered_qty` | int | Yes | Default `0`; populated on confirmation or resolution |
| `unaccounted_qty` | int | Yes | Default `0`; populated on agreed shortfall / zero-received / resolution |
| `dispute_reason` | string \| null | No | `OVER_RECEIPT`, `DONOR_DISPUTED`, `ZERO_RECEIVED`, `DISPUTED_ZERO_RECEIVED`, `null` |
| `investigation_id` | string \| null | No | Ref → `investigations._id` |
| `status` | string | Yes | Enum: `IN_TRANSIT`, `AWAITING_DONOR_ACK`, `CONFIRMED`, `CONFIRMED_WITH_SHORTFALL`, `DISPUTED`, `RESOLVED` |
| `otp_regeneration_count` | int | Yes | Starts at `0` (caps expired regenerations at `5`) |
| `sla_shelter_due_at` | Date | Yes | `dispatched_at + 24 hours` |
| `sla_shelter_overdue_notified_at` | Date \| null | No | Set by SLA job (never auto-confirms) |
| `sla_donor_due_at` | Date \| null | No | `shelter_counted_at + 24 hours` |
| `sla_donor_overdue_notified_at` | Date \| null | No | Set by SLA job (never auto-confirms) |
| `dispatch_idempotency_key` | string | Yes | **Unique** |
| `shelter_count_idempotency_key` | string \| null | No | Unique sparse |
| `ack_idempotency_key` | string \| null | No | Unique sparse |
| `dispatched_at` | Date | Yes | UTC |
| `completed_at` | Date \| null | No | UTC |
| `version` | int | Yes | Monotonic update guard (`$inc: 1`) |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

**Indexes:**
- `{ reservation_id: 1 }` (`unique: true`)
- `{ dispatch_idempotency_key: 1 }` (`unique: true`)
- `{ shelter_count_idempotency_key: 1 }` (`unique: true, sparse: true`)
- `{ ack_idempotency_key: 1 }` (`unique: true, sparse: true`)
- `{ status: 1, sla_shelter_due_at: 1 }` *(SLA monitor)*
- `{ status: 1, sla_donor_due_at: 1 }` *(SLA monitor)*
- `{ donor_id: 1, status: 1, created_at: -1 }`
- `{ shelter_id: 1, status: 1, created_at: -1 }`

**Example Document:**
```json
{
  "_id": "hnd_11112222-0001-4000-8000-000000000001",
  "reservation_id": "res_99990000-0001-4000-8000-000000000001",
  "lot_id": "lot_55556666-0001-4000-8000-000000000001",
  "donor_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "shelter_id": "shl_b2c3d4e5-0001-4000-8000-000000000001",
  "shelter_request_id": "req_77778888-0001-4000-8000-000000000001",
  "item_type": "BLANKET",
  "reserved_qty_snapshot": 18,
  "dispatched_qty": 15,
  "shelter_received_qty": 13,
  "shelter_count_note": "2 blankets missing from sack #2",
  "shelter_counted_at": "2026-12-20T05:00:00Z",
  "shelter_counted_by": "usr_9a8b7c6d-1111-4000-8000-000000000002",
  "donor_decision": null,
  "donor_ack_note": null,
  "donor_acked_at": null,
  "donor_acked_by": null,
  "confirmed_delivered_qty": 0,
  "unaccounted_qty": 0,
  "dispute_reason": null,
  "investigation_id": null,
  "status": "AWAITING_DONOR_ACK",
  "otp_regeneration_count": 0,
  "sla_shelter_due_at": "2026-12-21T04:10:00Z",
  "sla_shelter_overdue_notified_at": null,
  "sla_donor_due_at": "2026-12-21T05:00:00Z",
  "sla_donor_overdue_notified_at": null,
  "dispatch_idempotency_key": "f9e8d7c6-1111-4222-8333-000000000001",
  "shelter_count_idempotency_key": "a0b1c2d3-1111-4222-8333-000000000002",
  "ack_idempotency_key": null,
  "dispatched_at": "2026-12-20T04:10:00Z",
  "completed_at": null,
  "version": 2,
  "created_at": "2026-12-20T04:10:00Z",
  "updated_at": "2026-12-20T05:00:00Z"
}
```

---

### 2.9 `otp_records`
**Purpose:** Secure, single-use OTP verification records. Plaintext OTP is **never** stored anywhere.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `otp_<uuid4>` |
| `handover_id` | string | Yes | Ref → `handovers._id` |
| `otp_salt` | string | Yes | 16-byte random hex salt per OTP |
| `otp_hash` | string | Yes | `HMAC-SHA256(OTP_SECRET_KEY, f"{otp_salt}:{otp_code}")` hex |
| `status` | string | Yes | Enum: `ACTIVE`, `USED`, `EXPIRED`, `LOCKED`, `SUPERSEDED` |
| `failed_attempts` | int | Yes | `0` to `5` |
| `max_attempts` | int | Yes | Default `5` |
| `expires_at` | Date | Yes | `created_at + 15 minutes` |
| `used_at` | Date \| null | No | UTC |
| `locked_at` | Date \| null | No | UTC |
| `unlocked_by_admin_id` | string \| null | No | Ref → `users._id` if admin authorized reset after lock |
| `unlocked_at` | Date \| null | No | UTC |
| `generated_by` | string | Yes | Ref → `users._id` (Donor) |
| `generation_idempotency_key` | string | Yes | Unique key |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

> **Why no MongoDB TTL deletion index on `otp_records`?** We keep expired/used/locked OTP documents for audit trail inspection during investigations and demos! Expiry is enforced in application logic (`expires_at <= now`), transitioning `status` to `EXPIRED`.

**Indexes:**
- `{ handover_id: 1, status: 1 }`
- **Partial Unique Index:** `{ handover_id: 1 }` with `partialFilterExpression: { status: "ACTIVE" }` *(guarantees at most ONE active OTP per handover at the database level!)*
- `{ generation_idempotency_key: 1 }` (`unique: true`)

**Example Document:**
```json
{
  "_id": "otp_22223333-0001-4000-8000-000000000001",
  "handover_id": "hnd_11112222-0001-4000-8000-000000000001",
  "otp_salt": "c4f8912a7e30b5d199a0112233445566",
  "otp_hash": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
  "status": "USED",
  "failed_attempts": 1,
  "max_attempts": 5,
  "expires_at": "2026-12-20T04:30:00Z",
  "used_at": "2026-12-20T04:22:11Z",
  "locked_at": null,
  "unlocked_by_admin_id": null,
  "unlocked_at": null,
  "generated_by": "usr_7f1b2c9a-3e4d-4c8b-9a1f-112233445566",
  "generation_idempotency_key": "otp-gen-0001",
  "created_at": "2026-12-20T04:15:00Z",
  "updated_at": "2026-12-20T04:22:11Z"
}
```

---

### 2.10 `ledger_entries` ⭐ *(Append-Only Hash-Chained Ledger)*
**Purpose:** Immutable, tamper-evident audit log of every inventory, handover, dispute, investigation, and urgency event. **No updates or deletes permitted.**

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `ldg_<uuid4>` |
| `entry_number` | long/int | Yes | Strictly sequential: `1, 2, 3, ...`, **unique** |
| `prev_hash` | string | Yes | 64-char SHA-256 hex of entry `entry_number - 1` (`"0" * 64` for entry 1), **unique** |
| `entry_hash` | string | Yes | 64-char SHA-256 hex of canonical JSON of deterministic fields below, **unique** |
| `hash_version` | string | Yes | `"v1"` (for future algorithm upgrades without breaking verification) |
| `event_type` | string | Yes | Enum: `LOT_REGISTERED`, `STOCK_RESERVED`, `RESERVATION_RELEASED`, `STOCK_WITHDRAWN`, `STOCK_DISPATCHED`, `PARTIAL_DISPATCH_RELEASE`, `OTP_LOCKED`, `SHELTER_COUNT_SUBMITTED`, `HANDOVER_CONFIRMED`, `SHORTFALL_RECORDED`, `DISPUTE_OPENED`, `DISCREPANCY_RESOLVED`, `URGENCY_CHANGED`, `RECONCILIATION_MISMATCH` |
| `actor_user_id` | string | Yes | User ID or `"SYSTEM_WEATHER"` / `"SYSTEM_RECONCILIATION"` |
| `actor_role` | string | Yes | `DONOR`, `SHELTER`, `ADMIN`, `SYSTEM` |
| `lot_id` | string \| null | No | Ref → `inventory_lots._id` (null for `URGENCY_CHANGED` / global alerts) |
| `shelter_id` | string \| null | No | Ref → `shelters._id` |
| `donor_id` | string \| null | No | Ref → `donors._id` |
| `reservation_id` | string \| null | No | Ref → `reservations._id` |
| `handover_id` | string \| null | No | Ref → `handovers._id` |
| `investigation_id` | string \| null | No | Ref → `investigations._id` |
| `qty_deltas` | object | Yes | Integer deltas across the 7 states (e.g., `{"available": -10, "reserved": 10}`); empty `{}` for non-inventory events |
| `metadata` | object | Yes | Canonical JSON-serializable event details (NO secrets, NO OTP plaintext!) |
| `correlation_id` | string | Yes | Request/job trace ID |
| `occurred_at` | string | Yes | Exact UTC ISO-8601 string with `Z` (stored as string so BSON millisecond rounding cannot break hash verification!) |
| `created_at` | Date | Yes | BSON UTC Date for range indexing |

> **Why store `occurred_at` as an ISO-8601 string for hashing?** MongoDB BSON `Date` truncates microseconds to milliseconds. Hashing a `Z` string generated once at write time guarantees byte-for-byte deterministic recomputation in Python reconciliation forever.

**Indexes:**
- `{ entry_number: 1 }` (`unique: true`)
- `{ prev_hash: 1 }` (`unique: true`)
- `{ entry_hash: 1 }` (`unique: true`)
- `{ lot_id: 1, entry_number: 1 }`
- `{ handover_id: 1, entry_number: 1 }`
- `{ shelter_id: 1, entry_number: 1 }`
- `{ event_type: 1, created_at: -1 }`

**Example Document:**
```json
{
  "_id": "ldg_44445555-0001-4000-8000-000000000012",
  "entry_number": 12,
  "prev_hash": "5d41402abc4b2a76b9719d911017c592e4e4a1f00000000000000000000000ab",
  "entry_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "hash_version": "v1",
  "event_type": "STOCK_RESERVED",
  "actor_user_id": "usr_7f1b2c9a-3e4d-4c8b-9a1f-112233445566",
  "actor_role": "DONOR",
  "lot_id": "lot_55556666-0001-4000-8000-000000000001",
  "shelter_id": "shl_b2c3d4e5-0001-4000-8000-000000000001",
  "donor_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "reservation_id": "res_99990000-0001-4000-8000-000000000001",
  "handover_id": null,
  "investigation_id": null,
  "qty_deltas": {
    "available": -18,
    "reserved": 18
  },
  "metadata": {
    "item_type": "BLANKET",
    "shelter_request_id": "req_77778888-0001-4000-8000-000000000001",
    "reserved_qty": 18
  },
  "correlation_id": "corr-9b8a7c6d",
  "occurred_at": "2026-12-20T03:45:00.123Z",
  "created_at": "2026-12-20T03:45:00.123Z"
}
```

---

### 2.11 `investigations`
**Purpose:** Tracks admin investigations for shortfalls, zero-receipts, over-receipts, and disputed handovers.

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `inv_<uuid4>` |
| `handover_id` | string | Yes | Ref → `handovers._id` (unique per active case) |
| `lot_id` | string | Yes | Ref → `inventory_lots._id` |
| `donor_id` | string | Yes | Ref → `donors._id` |
| `shelter_id` | string | Yes | Ref → `shelters._id` |
| `reason` | string | Yes | Enum: `SHORTFALL`, `ZERO_RECEIVED`, `OVER_RECEIPT`, `DONOR_DISPUTED`, `DISPUTED_ZERO_RECEIVED` |
| `source_inventory_state` | string | Yes | `IN_TRANSIT` (if disputed/over-receipt) or `UNACCOUNTED` (if agreed shortfall/zero-received) |
| `dispatched_qty` | int | Yes | Snapshot from handover |
| `shelter_received_qty` | int | Yes | Snapshot from handover |
| `discrepancy_qty` | int | Yes | Quantity requiring reconciliation (`dispatched - received` for shortfall/zero/dispute; `received - dispatched` for over-receipt; `dispatched` if full disputed handover) |
| `status` | string | Yes | Enum: `OPEN`, `UNDER_REVIEW`, `RESOLVED` |
| `assigned_admin_id` | string \| null | No | Set when admin claims investigation |
| `claimed_at` | Date \| null | No | UTC |
| `resolution` | object \| null | No | Populated on `RESOLVED` (see below) |
| `created_at` | Date | Yes | UTC |
| `updated_at` | Date | Yes | UTC |

`resolution` sub-document:
| Sub-field | Type | Rules |
|---|---|---|
| `found_at_shelter_qty` | int | `>= 0` (moves to `delivered`) |
| `returned_to_donor_qty` | int | `>= 0` (moves to `available`) |
| `confirmed_lost_qty` | int | `>= 0` (moves to `lost`, via `unaccounted` if coming from `in_transit`) |
| `over_receipt_note` | string \| null | For `OVER_RECEIPT` only: `COUNTING_ERROR`, `EXTRA_UNLOGGED_UNITS`, `WRONG_LOT_MIXUP` |
| `evidence_note` | string | **Required, `len(trimmed) >= 20` characters** |
| `resolved_by_admin_id` | string | Ref → `users._id` |
| `resolved_at` | Date | UTC |

**Validation Rule (Standard Discrepancy/Shortfall):**
`found_at_shelter_qty + returned_to_donor_qty + confirmed_lost_qty == qty_under_investigation`
- If `source_inventory_state == UNACCOUNTED`: `qty_under_investigation = dispatched_qty - shelter_received_qty` (the amount currently in `unaccounted`).
- If `source_inventory_state == IN_TRANSIT` (disputed normal/shortfall/zero): `qty_under_investigation = dispatched_qty` (all dispatched units remain in `in_transit` until resolved).
- If `reason == OVER_RECEIPT`: `qty_under_investigation = dispatched_qty` (admin confirms actual disposition of the `dispatched_qty` units belonging to this lot without inflating `total_registered_qty`!). See [07_HANDOVER_AND_OTP_WORKFLOW.md](07_HANDOVER_AND_OTP_WORKFLOW.md).

**Indexes:**
- `{ handover_id: 1 }` (`unique: true`)
- `{ status: 1, created_at: 1 }`
- `{ assigned_admin_id: 1, status: 1 }`

**Example Document:**
```json
{
  "_id": "inv_66667777-0001-4000-8000-000000000001",
  "handover_id": "hnd_11112222-0001-4000-8000-000000000001",
  "lot_id": "lot_55556666-0001-4000-8000-000000000001",
  "donor_id": "dnr_a1b2c3d4-0001-4000-8000-000000000001",
  "shelter_id": "shl_b2c3d4e5-0001-4000-8000-000000000001",
  "reason": "SHORTFALL",
  "source_inventory_state": "UNACCOUNTED",
  "dispatched_qty": 15,
  "shelter_received_qty": 13,
  "discrepancy_qty": 2,
  "status": "RESOLVED",
  "assigned_admin_id": "usr_admin-0001",
  "claimed_at": "2026-12-20T06:00:00Z",
  "resolution": {
    "found_at_shelter_qty": 1,
    "returned_to_donor_qty": 0,
    "confirmed_lost_qty": 1,
    "over_receipt_note": null,
    "evidence_note": "Shelter located 1 blanket in lobby storeroom; 1 torn blanket discarded in transit per photo log #44.",
    "resolved_by_admin_id": "usr_admin-0001",
    "resolved_at": "2026-12-20T07:15:00Z"
  },
  "created_at": "2026-12-20T05:10:00Z",
  "updated_at": "2026-12-20T07:15:00Z"
}
```

---

### 2.12 `weather_records`
**Purpose:** Append-only log of every weather fetch attempt for every verified shelter (supports auditing, debugging API failures, and displaying history).

| Field | Type | Required | Validation / Rules |
|---|---|---|---|
| `_id` | string | Yes | Prefix `wtr_<uuid4>` |
| `shelter_id` | string | Yes | Ref → `shelters._id` |
| `provider` | string | Yes | `open_meteo` \| `mock` |
| `status` | string | Yes | `SUCCESS` \| `FAILURE` |
| `forecast_min_temp_c` | double \| null | No | Null if `FAILURE` |
| `forecast_window_hours` | int | Yes | Default `24` (next night's minimum temp) |
| `computed_urgency` | string \| null | No | Threshold output for this reading (`CRITICAL`/`HIGH`/`MEDIUM`/`LOW`) |
| `applied_weather_urgency` | string | Yes | Actual shelter weather urgency *after* hysteresis rule |
| `hysteresis_action` | string | Yes | `INITIALIZED`, `ESCALATED_IMMEDIATELY`, `PENDING_DEESCALATION_1_OF_2`, `DEESCALATED_2_OF_2`, `UNCHANGED`, `PRESERVED_ON_FAILURE` |
| `error_message` | string \| null | No | Populated on `FAILURE` |
| `raw_payload_summary` | object \| null | No | Small subset of API response (forecast date, hourly min) |
| `fetched_at` | Date | Yes | UTC |

**Indexes:**
- `{ shelter_id: 1, fetched_at: -1 }`
- `{ status: 1, fetched_at: -1 }`

**Example Document:**
```json
{
  "_id": "wtr_88889999-0001-4000-8000-000000000001",
  "shelter_id": "shl_b2c3d4e5-0001-4000-8000-000000000001",
  "provider": "open_meteo",
  "status": "SUCCESS",
  "forecast_min_temp_c": 3.2,
  "forecast_window_hours": 24,
  "computed_urgency": "CRITICAL",
  "applied_weather_urgency": "CRITICAL",
  "hysteresis_action": "ESCALATED_IMMEDIATELY",
  "error_message": null,
  "raw_payload_summary": { "forecast_date": "2026-12-20", "temp_min_c": 3.2 },
  "fetched_at": "2026-12-20T03:00:00Z"
}
```

---

### 2.13 `system_settings`
**Purpose:** Key-value configuration documents, atomic ledger sequence counter, and last reconciliation run snapshot.

| Document `_id` | Key Fields | Purpose |
|---|---|---|
| `"ledger_sequence"` | `{ seq: int, last_hash: string, updated_at: Date }` | Atomic monotonic counter for `ledger_entries.entry_number` |
| `"cold_night_config"` | `{ critical_max_c: 4.0, high_max_c: 8.0, medium_max_c: 12.0, stale_after_hours: 6, consecutive_required_to_lower: 2, active_provider: "open_meteo" }` | Configurable demo thresholds |
| `"policy_config"` | `{ require_donor_verification: true, otp_ttl_minutes: 15, otp_max_attempts: 5, otp_max_regenerations: 5, sla_hours: 24 }` | Business rules |
| `"last_reconciliation"` | `{ run_id, status: "HEALTHY"\|"MISMATCH_FOUND", checked_at, lots_checked, ledger_entries_checked, discrepancies: [...] }` | Admin dashboard snapshot (never auto-repairs!) |

**Example Document (`ledger_sequence`):**
```json
{
  "_id": "ledger_sequence",
  "seq": 12,
  "last_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "updated_at": "2026-12-20T03:45:00Z"
}
```

---

## 3. Atomic Conditional Inventory Updates (Preventing Overselling)

Two simultaneous donor requests trying to reserve 15 blankets each from a lot with `available_qty = 20` **MUST** allow exactly one to succeed and one to fail with `409 INSUFFICIENT_STOCK`.

### Atomic Reservation Pattern (Single-Document Guard — Works on Standalone AND Replica Set)
```python
updated_lot = db.inventory_lots.find_one_and_update(
    filter={
        "_id": lot_id,
        "available_qty": {"$gte": qty},   # <-- atomic guard evaluated inside WiredTiger row lock
    },
    update={
        "$inc": {
            "available_qty": -qty,
            "reserved_qty": qty,
            "version": 1,
        },
        "$set": {"updated_at": now},
    },
    return_document=ReturnDocument.AFTER,
    session=session,  # None on standalone; ClientSession on replica set
)
if updated_lot is None:
    raise InsufficientStockError(...)
```

### Atomic Dispatch Pattern (With Automatic Partial-Dispatch Release)
```python
undispatched = reserved_qty - dispatched_qty
updated_lot = db.inventory_lots.find_one_and_update(
    filter={
        "_id": lot_id,
        "reserved_qty": {"$gte": reserved_qty},
    },
    update={
        "$inc": {
            "reserved_qty": -reserved_qty,
            "in_transit_qty": dispatched_qty,
            "available_qty": undispatched,
            "version": 1,
        },
        "$set": {"updated_at": now},
    },
    return_document=ReturnDocument.AFTER,
    session=session,
)
```

### Atomic OTP Attempt Guard (Preventing Brute-Force Race Condition)
```python
# Atomically reserve 1 attempt ONLY if ACTIVE, unexpired, and failed_attempts < 5
# On mismatch:
otp_doc = db.otp_records.find_one_and_update(
    filter={
        "_id": otp_id,
        "status": "ACTIVE",
        "failed_attempts": {"$lt": 5},
    },
    update={
        "$inc": {"failed_attempts": 1},
        "$set": {"updated_at": now},
    },
    return_document=ReturnDocument.AFTER,
    session=session,
)
if otp_doc and otp_doc["failed_attempts"] >= 5:
    # Flip to LOCKED (conditional so it only triggers once)
    db.otp_records.update_one(
        {"_id": otp_id, "status": "ACTIVE", "failed_attempts": {"$gte": 5}},
        {"$set": {"status": "LOCKED", "locked_at": now, "updated_at": now}},
        session=session,
    )
```

---

## 4. Transaction Strategy: Standalone vs. Replica Set

**Do NOT assume standalone MongoDB supports multi-document transactions.** Calling `session.start_transaction()` on a standalone `mongod` raises `OperationFailure: Transaction numbers are only allowed on a replica set member or mongos`.

### Supported Operating Modes

| Mode | How to Start Locally | Multi-Doc ACID Transactions? | Recommended Use |
|---|---|---|---|
| **Single-Node Local Replica Set (`rs0`)** *(Recommended)* | `mongod --dbpath <path> --replSet rs0` then once: `mongosh --eval "rs.initiate()"` *(Zero Docker, zero AWS!)* | **YES** — full ACID commit across `inventory_lots` + `reservations` + `shelter_requests` + `ledger_entries` | Hackathon dev, demo day, concurrency tests |
| **Standalone MongoDB** *(Fallback)* | Default Windows MongoDB service (`mongod`) | **NO** — single-document atomicity only | Quick setup if replica set cannot be enabled |

### Runtime Auto-Detection (`app/core/database.py`)
At startup, the backend runs `client.admin.command("hello")`:
- If `"setName"` is present (replica set active) and `MONGODB_TRANSACTIONS_ENABLED != "false"`: enable transactional wrapper `with client.start_session() as s: with s.start_transaction():`.
- Otherwise, log a prominent **Powertools WARNING** (`"Running without multi-document transactions (standalone MongoDB)"`) and pass `session=None`.

### Compensation & Safety in Standalone Mode (Fallback)
If running standalone and a step fails mid-way (e.g., `inventory_lots` updated, then `reservations.insert_one` fails):
1. **Unique `idempotency_key` check FIRST** before mutating `inventory_lots`.
2. Perform compensating reversal (`available_qty += qty, reserved_qty -= qty`) inside a `try/except` block if the secondary insert fails.
3. Because `ledger_entries` uses an atomic `ledger_sequence` `$inc` + unique `entry_number`/`prev_hash` indexes, concurrent ledger appends retry up to 5 times on `DuplicateKeyError`.
4. Even if the process crashes hard between `inventory_lots` and `ledger_entries`, the scheduled **Reconciliation Job** detects the discrepancy on its very next run and flags it for Admin review (**never auto-repairs**).

> **Bottom Line for Team:** Spend 2 minutes enabling local single-node replica set `rs0` on MongoDB Community Server so `inventory_lots` and `ledger_entries` commit atomically every time. Keep the fallback documented and tested so the app never falsely assumes transactions exist.
