# 07 — Handover and OTP Workflow (Two-Party Proof of Custody)

> Visual reference: [diagrams/handover_workflow.mmd](diagrams/handover_workflow.mmd)

This module prevents "ghost deliveries," silent shortfalls, and double-confirmation bugs by requiring **independent evidence from both the shelter and the donor** before any dispatched inventory becomes `Delivered`.

---

## 1. The Exact 10-Step Custody Workflow

| Step | Actor | Action | Inventory State Effect | Handover Status |
|---|---|---|---|---|
| 1 | Donor | Reserves `reserved_qty` of an open lot for a **verified** shelter | `Available -= r`, `Reserved += r` | *(reservation `ACTIVE`)* |
| 2 | Donor | Dispatches actual `dispatched_qty` (`1 <= d <= r`) | `Reserved -= r`, `In transit += d` | `IN_TRANSIT` |
| 3 | System | Automatically releases undispatched `r - d` | `Available += (r - d)` | `IN_TRANSIT` |
| 4 | Donor | Requests generation of 6-digit OTP | None | `IN_TRANSIT` |
| 5 | System | Generates CSPRNG 6-digit OTP, stores **HMAC-SHA256 hash only**, returns plaintext **once**, sets `expires_at = +15 min` | None | `IN_TRANSIT` |
| 6 | System | Enforces max **5 failed attempts**; on 5th failure sets `otp.status = LOCKED` + ledger/alert | None | `IN_TRANSIT` |
| 7 | Shelter | Physically counts received blankets/jackets | None | `IN_TRANSIT` |
| 8 | Shelter | Submits `otp_code` + `received_qty` + optional note | **NONE (Zero movement!)** | `AWAITING_DONOR_ACK` *(or `DISPUTED` if over-receipt)* |
| 9 | System | Consumes OTP (`USED`), stores blind count, logs `SHELTER_COUNT_SUBMITTED` | **NONE (Zero movement!)** | `AWAITING_DONOR_ACK` *(or `DISPUTED`)* |
| 10 | Donor | Independently views shelter's count and clicks **Agree** or **Dispute** | Moves per outcome matrix below | `CONFIRMED` / `CONFIRMED_WITH_SHORTFALL` / `DISPUTED` |

---

## 2. Complete Outcome Matrix

| Case | Condition | Donor Action | Inventory Movement | Handover Status | Investigation Opened? |
|---|---|---|---|---|---|
| **Perfect Match** | `received == dispatched` | `AGREE` | `T -= d`, `D += d` | `CONFIRMED` | No |
| **Agreed Shortfall** | `0 < received < dispatched` | `AGREE` | `T -= d`, `D += rec`, `U += (d - rec)` | `CONFIRMED_WITH_SHORTFALL` | **Yes** (`SHORTFALL`, source `UNACCOUNTED`, qty `d - rec`) |
| **Zero Received (Agreed)** | `received == 0` | `AGREE` | `T -= d`, `U += d` | `CONFIRMED_WITH_SHORTFALL` | **Yes** (`ZERO_RECEIVED`, source `UNACCOUNTED`, qty `d`) |
| **Zero Received (Disputed)** | `received == 0` | `DISPUTE` | **None** (`d` stays in `T`) | `DISPUTED` | **Yes** (`DISPUTED_ZERO_RECEIVED`, source `IN_TRANSIT`, qty `d`) |
| **Disputed Handover** | `0 < received <= dispatched` | `DISPUTE` | **None** (`d` stays in `T`) | `DISPUTED` | **Yes** (`DONOR_DISPUTED`, source `IN_TRANSIT`, qty `d`) |
| **Over-Receipt** | `received > dispatched` | **Blocked** *(cannot Agree!)* | **None** (`d` stays in `T`) | `DISPUTED` *(immediate at step 8)* | **Yes** (`OVER_RECEIPT`, source `IN_TRANSIT`, qty `d`) |
| **Shelter SLA > 24h** | No count submitted within 24h of dispatch | N/A | **None** | Remains `IN_TRANSIT` | Admin alert flagged (**never auto-confirmed**) |
| **Donor SLA > 24h** | No Agree/Dispute within 24h of shelter count | N/A | **None** | Remains `AWAITING_DONOR_ACK` | Admin alert flagged (**never auto-confirmed**) |

*(Key: `T` = In transit, `D` = Delivered, `U` = Unaccounted, `d` = dispatched_qty, `rec` = shelter_received_qty)*

### Over-Receipt Resolution Rule *(How Balance Stays Exact)*
When `shelter_received_qty > dispatched_qty` (e.g., donor logged 15, shelter counted 18), adding 18 to `delivered` would break `total_registered_qty` for the lot! Therefore, Admin records one of three findings in `resolution.over_receipt_note`:
1. **`COUNTING_ERROR`** — Shelter miscounted; actual units from this lot are split (`found_at_shelter + returned + lost == dispatched_qty`).
2. **`EXTRA_UNLOGGED_UNITS`** — Donor accidentally packed 3 extra unlogged blankets; Admin resolves the 15 dispatched units cleanly (`delivered = 15`), and instructs donor to register the 3 extra units as a **separate inventory lot** (or adjustment) so the original lot stays balanced.
3. **`WRONG_LOT_MIXUP`** — Items belonged to another shipment; Admin resolves the 15 dispatched units accurately and cross-references the other handover ID in `evidence_note`.

In **all** cases, `found_at_shelter_qty + returned_to_donor_qty + confirmed_lost_qty == dispatched_qty` for the original lot.

---

## 3. OTP Security Design & Lifecycle

### Cryptographic Generation & Storage
```python
import hashlib, hmac, secrets

def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"

def hash_otp(otp_code: str, salt_hex: str, server_pepper: str) -> str:
    message = f"{salt_hex}:{otp_code}".encode("utf-8")
    return hmac.new(server_pepper.encode("utf-8"), message, hashlib.sha256).hexdigest()

def verify_otp(submitted_code: str, salt_hex: str, stored_hash: str, server_pepper: str) -> bool:
    candidate_hash = hash_otp(submitted_code, salt_hex, server_pepper)
    return hmac.compare_digest(candidate_hash, stored_hash)
```
**Security Rules:**
1. Plaintext `otp_code` exists **only** in the memory of the `POST /handovers/{id}/otp` response and is **never** written to MongoDB, Powertools logs, error payloads, or `ledger_entries`.
2. Uses `secrets.randbelow` (OS CSPRNG), never `random`.
3. Uses constant-time `hmac.compare_digest` to prevent timing attacks.
4. Per-OTP 16-byte random salt + server-side `OTP_SECRET_KEY` pepper defeats rainbow-table attacks across the 1,000,000-code space.
5. **Partial Unique Index** on `otp_records` guarantees **at most one `ACTIVE` OTP per handover**.
6. FastAPI/Pydantic validates request format (`^\d{6}$` and `received_qty >= 0`) **before** touching OTP attempt counters.

### OTP State Machine

```text
  [Generate] ──► ACTIVE ──(valid submit)──────────► USED (terminal; single-use)
                   │
                   ├──(now >= expires_at, 15m)────► EXPIRED ──(donor regenerates, max 5)──► SUPERSEDED
                   ├──(donor regenerates early)───► SUPERSEDED
                   └──(5th failed attempt)────────► LOCKED ──(Admin unlock only!)──────────► SUPERSEDED
```

### Handling Expired vs. Locked OTPs (ADR-007)
- **`EXPIRED`:** Donor may directly call `POST /handovers/{id}/otp` to supersede the old record and issue a fresh 6-digit OTP (capped at **5 regenerations** per handover).
- **`LOCKED` (5 wrong attempts):** Treated as a potential tampering/security event:
  - System appends `OTP_LOCKED` to the Honest Ledger.
  - Donor receives `409 OTP_LOCKED_REQUIRES_ADMIN` if trying to regenerate directly.
  - Admin verifies off-band with donor/shelter, clicks **Unlock OTP** (`POST /admin/handovers/{id}/unlock-otp`), which marks the locked OTP as audited/unlocked and allows the donor to generate a fresh OTP.

---

## 4. Idempotency & Duplicate-Request Protection

Network timeouts and double-clicks must **never** complete the same handover twice or deduct stock twice.

| Action | Protection Mechanism |
|---|---|
| Dispatch (`POST /handovers/dispatch`) | Unique `reservation_id` index on `handovers` + unique `dispatch_idempotency_key` + atomic reservation `status: "ACTIVE" → "DISPATCHED"` |
| Generate OTP (`POST /handovers/{id}/otp`) | Unique `generation_idempotency_key` on `otp_records` (note: if retried with same key after response dropped, returns `409 OTP_ALREADY_ISSUED_USE_NEW_KEY` without re-exposing plaintext!) |
| Shelter Count (`POST /handovers/{id}/shelter-count`) | Unique sparse `shelter_count_idempotency_key` + atomic handover `status: "IN_TRANSIT" → "AWAITING_DONOR_ACK"` + OTP `status: "ACTIVE" → "USED"` |
| Donor Acknowledge (`POST /handovers/{id}/acknowledge`) | Unique sparse `ack_idempotency_key` + atomic handover `status: "AWAITING_DONOR_ACK" → "CONFIRMED" | "CONFIRMED_WITH_SHORTFALL" | "DISPUTED"` |
| Admin Resolve (`POST /investigations/{id}/resolve`) | Atomic investigation `status: "UNDER_REVIEW" → "RESOLVED"` inside transition |

---

## 5. 24-Hour SLA Monitoring Job (No Auto-Confirmation!)

Runs periodically via local scheduler (`app/jobs/sla_monitor.py`) and is defined as an EventBridge-scheduled Lambda blueprint (`handlers/sla_monitor_handler.py`):

1. Query `handovers` where `status == "IN_TRANSIT"` AND `sla_shelter_due_at <= now` AND `sla_shelter_overdue_notified_at == null`.
   - Set `sla_shelter_overdue_notified_at = now`.
   - Log Powertools structured warning & metric `ShelterCountSLAOverdue`.
   - **DO NOT** move inventory or change status.
2. Query `handovers` where `status == "AWAITING_DONOR_ACK"` AND `sla_donor_due_at <= now` AND `sla_donor_overdue_notified_at == null`.
   - Set `sla_donor_overdue_notified_at = now`.
   - Log Powertools structured warning & metric `DonorAckSLAOverdue`.
   - **DO NOT** auto-confirm or move inventory!
3. Both overdue lists appear prominently on `/admin/dashboard/overview` and `/admin/sla-overdue`.
