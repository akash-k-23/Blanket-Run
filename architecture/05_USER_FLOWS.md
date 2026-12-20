# 05 — User Flows (End-to-End Journeys)

> Visual reference: [diagrams/end_to_end_flow.mmd](diagrams/end_to_end_flow.mmd)

This document traces the primary and edge-case journeys across **Donor**, **Shelter**, and **Admin** roles so frontend and backend developers share identical expectations for screens, states, and messages.

---

## 1. Donor End-to-End Journey

### 1.1 Onboarding & Verification
1. Donor opens `/register`, selects role `DONOR`, submits email, name, phone, and password.
2. Redirected to `/donor/profile` to fill `display_name`, `donor_type` (`INDIVIDUAL` / `ORGANIZATION`), optional registration ID, and city.
3. Banner displays **"Pending Admin Verification"**. Donor can prepare collection points and draft inventory lots, **OR** if `require_donor_verification = true`, Reserve & Dispatch actions remain disabled with a clear message until Admin approves.
4. Once Admin approves, donor sees a green **Verified Donor** badge.

### 1.2 Managing Collection Points & Inventory Lots
1. Donor opens `/donor/collection-points` and adds a physical storage location (e.g., *"Hostel Block B Storage"* — plain text address & hours, no map).
2. Donor opens `/donor/inventory` and clicks **Register Lot**: selects collection point, `BLANKET` or `JACKET`, condition (`NEW` / `CLEAN_USED`), size label, and integer quantity (e.g., `50`).
3. System records `LOT_REGISTERED` in the Honest Ledger and shows the 7-state breakdown (`Available: 50`, all others `0`).
4. Donor may click **Withdraw** on any lot to pull damaged/unusable units strictly from `Available` (`available_qty >= qty`), creating `STOCK_WITHDRAWN`.

### 1.3 Browsing Urgent Shelters & Reserving Stock
1. Donor opens `/donor/needs-board`.
2. Open verified shelter requirements appear sorted by **Final Urgency DESC** (`CRITICAL` → `HIGH` → `MEDIUM` → `LOW`), then **Needed-By Date ASC**.
3. Each card shows: shelter name, city, item type, `remaining_needed_qty`, `needed_by_date`, final urgency badge, weather reason (e.g., *"3.2°C forecast min"*), and a **Stale Data** badge if weather is >6h old.
4. Donor clicks **Reserve Stock**, selects one of their open lots of matching `item_type`, enters `quantity`, and confirms (frontend attaches a fresh UUID `Idempotency-Key` per user intent).
5. If another donor took the last units a millisecond earlier, UI displays a clear `409 INSUFFICIENT_STOCK` toast and refreshes availability.

### 1.4 Dispatching, Generating OTP & Acknowledging Delivery
1. Donor opens `/donor/reservations` and clicks **Dispatch** on an `ACTIVE` reservation.
2. Donor enters actual `dispatched_qty` (e.g., `15` out of `18` reserved). UI shows preview: *"15 → In Transit · 3 → Returned to Available"*.
3. On handover detail screen `/handovers/{id}`, donor clicks **Generate 6-Digit OTP**.
4. A one-time modal displays the 6-digit code + 15-minute countdown + copy button + warning: **"This code is shown ONLY ONCE and will not be viewable after closing."**
5. Donor shares the OTP directly with the shelter (outside the app — no SMS/WhatsApp).
6. Once the shelter submits their count, handover moves to `AWAITING_DONOR_ACK`.
7. Donor opens `/handovers/{id}`, inspects `dispatched_qty` vs `shelter_received_qty` + shelter's note, and clicks **Agree** or **Dispute**:
   - **Agree (match):** Handover `CONFIRMED`, items `Delivered`.
   - **Agree (shortfall):** Handover `CONFIRMED_WITH_SHORTFALL`, received `Delivered`, missing `Unaccounted`, auto-opened investigation.
   - **Agree (zero received):** All dispatched move to `Unaccounted`, auto-opened `ZERO_RECEIVED` investigation.
   - **Dispute:** Zero inventory moves; handover freezes `DISPUTED` for Admin investigation.
   - **Over-receipt (auto-disputed):** Agree button is hidden/disabled with explanation *"Over-receipt requires Admin investigation."*

---

## 2. Shelter End-to-End Journey

### 2.1 Onboarding & Verification
1. Shelter registers with role `SHELTER`.
2. Completes `/shelter/profile` with organization name, NGO registration number, contact details, full plain-text address, and numeric `latitude` / `longitude` (plain decimal inputs — no map widget).
3. Banner states **"Pending Admin Verification — You cannot receive donations until verified."**

### 2.2 Monitoring Urgency & Posting Requirements
1. Once verified, shelter opens `/shelter/dashboard`.
2. Prominent **Urgency Card** shows:
   - **Final Urgency Badge** (`CRITICAL` / `HIGH` / `MEDIUM` / `LOW`)
   - **Declared Urgency** vs **Weather Urgency**
   - **Plain-English Reason** (e.g., *"Weather forecast minimum of 3.2°C pushed urgency to Critical"*, or *"Shelter declared High; weather is Medium (10.5°C)"*)
   - **Pending De-escalation Indicator** (e.g., *"Cooling forecast rose to 10.5°C (1 of 2 readings required to lower from Critical)"*)
   - **Last Updated Time** + amber **Stale Weather Notice** if ≥6 hours old.
3. Shelter posts requirements on `/shelter/requests` (`item_type`, `requested_qty`, `needed_by_date`, `shelter_declared_urgency`, notes).
4. **Edge case — Lowering requirement:** If a shelter lowers `requested_qty` below `reserved + in_transit + delivered`, the UI warns clearly: *"Existing reservations and in-transit shipments will NOT be automatically changed or cancelled."*

### 2.3 Receiving Goods & Submitting Blind Physical Count
1. Shelter opens `/shelter/incoming` and sees handovers with status `IN_TRANSIT`.
2. **Important blind-count note:** Shelter counts the physical blankets/jackets received and enters both:
   - `otp_code` (6 digits received from donor)
   - `received_qty` (integer ≥ 0)
   - Optional `note` (condition / missing bundle info)
3. UI enforces clarity: *"Submitting your count does NOT complete delivery. The donor must independently agree."*
4. Error handling shown clearly:
   - Wrong OTP: *"Invalid OTP. X attempts remaining before lock."*
   - 5th wrong OTP: *"OTP is locked due to too many failed attempts. An Admin must unlock this handover."*
   - Expired OTP (>15 min): *"OTP expired. Ask the donor to generate a new code."*
5. On valid submission:
   - If `received_qty <= dispatched_qty`: status `AWAITING_DONOR_ACK`.
   - If `received_qty > dispatched_qty`: immediate `DISPUTED (OVER_RECEIPT)` badge + notice that Admin will investigate.

---

## 3. Admin End-to-End Journey

### 3.1 Verification Queue
1. Admin opens `/admin/verifications`.
2. Reviews pending donors and shelters (registration ID, address, coordinates, phone).
3. Clicks **Approve** (immediately enables receiving/allocating) or **Reject** (requires written reason ≥ 10 chars).

### 3.2 Weather & Urgency Monitoring
1. Admin opens `/admin/weather`.
2. Sees a table of all verified shelters: city, lat/lon, declared urgency, weather urgency, final urgency, last forecast min °C, pending lower reading (`1/2`), last successful fetch time, failure count, and stale badge.
3. Can click **Refresh Weather Now** (and in local mock mode, enter a simulated temperature to demonstrate escalation & 2-consecutive-reading hysteresis live).

### 3.3 SLA Overdue & Locked OTP Alerts
1. Admin opens `/admin/alerts` (or dashboard overview).
2. Sees:
   - Handovers overdue >24h awaiting **shelter count**.
   - Handovers overdue >24h awaiting **donor acknowledgement** (never auto-confirmed!).
   - Handovers with **locked OTPs** (with **Unlock OTP** action button).

### 3.4 Claiming & Resolving Investigations
1. Admin opens `/admin/investigations`, sees `OPEN` cases (`SHORTFALL`, `ZERO_RECEIVED`, `OVER_RECEIPT`, `DONOR_DISPUTED`, `DISPUTED_ZERO_RECEIVED`).
2. Clicks **Claim Case** → status becomes `UNDER_REVIEW` assigned to this admin.
3. Case detail view displays:
   - Side-by-side comparison: Donor's `dispatched_qty` vs Shelter's `shelter_received_qty` + both notes.
   - Complete chronological **Ledger Timeline** linked to that `handover_id` / `lot_id`.
   - Current inventory state where disputed/missing goods sit (`Unaccounted` or `In Transit`).
4. Admin fills resolution split form:
   - `found_at_shelter_qty` (→ `Delivered`)
   - `returned_to_donor_qty` (→ `Available`)
   - `confirmed_lost_qty` (→ `Lost`, passing through `Unaccounted` automatically if still `In Transit`)
   - Live sum validator shows: `Found + Returned + Lost == Required Qty`.
   - Mandatory **Evidence Note** (`≥ 20 characters` counter).
5. Submits → inventory moves atomically, `DISCREPANCY_RESOLVED` ledger entry (plus `SHORTFALL_RECORDED` if moving from `In Transit` to `Lost`) appends permanently.

### 3.5 Honest Ledger Audit & Reconciliation
1. Admin opens `/admin/ledger` to inspect the hash-chained entries (`entry_number`, `prev_hash` prefix, `entry_hash` prefix, `event_type`, `qty_deltas`, actor, timestamp).
2. Clicks **Verify Hash Chain** to recompute every SHA-256 hash from entry 1 to latest and display green `CHAIN VALID` or red `TAMPER DETECTED AT #N`.
3. Clicks **Run Reconciliation** (or inspects latest scheduled run) to check balance equations, ledger replay vs `inventory_lots`, and cross-collection consistency — reports mismatches cleanly with **no auto-repair**.
