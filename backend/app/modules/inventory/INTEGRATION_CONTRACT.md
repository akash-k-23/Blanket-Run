# Donation & Inventory — Integration Contract (Member 2)

## 1. Provided to All Modules (Shared Database Infrastructure)
- `app.core.database.get_db() -> Database` — singleton `MongoClient` database provider
- `app.core.database.transactions_enabled() -> bool` — detects replica set (`rs0`) vs standalone
- `app.core.database.run_with_optional_transaction(db, fn)` — executes `fn(session)` inside an ACID transaction on replica sets or passes `session=None` on standalone MongoDB with warning log
- `app.core.indexes.ensure_all_indexes(db)` — registers Member 1 and Member 2 indexes on startup (add M3/M4 `ensure_indexes(db)` here)

## 2. Provided to Member 3 (Shelter Requirements & Cold-Night Trigger)
Concrete adapter for Member 3's `ReservationCheckPort` (`origin/pradesh:backend/app/modules/shelters/service.py`):
- Class: `app.modules.inventory.adapters.ReservationCheckAdapter`
- Factory: `app.modules.inventory.adapters.build_reservation_check_adapter(db)`
- FastAPI dependency: `app.modules.inventory.dependencies.get_reservation_check_port`
- Signature: `has_active_reservation(self, requirement_id: str) -> bool`
  - Returns `True` iff at least one document in `reservations` has `shelter_request_id == requirement_id` and `status == "ACTIVE"`.
  - Uses compound index `idx_res_request_status` (`{ shelter_request_id: 1, status: 1 }`).
  - Zero circular imports (structural protocol compatibility — does not import `app.modules.shelters`).
  - Invalid/blank `requirement_id` raises `InventoryValidationError` (fail-closed); PyMongo errors are logged (error type only) and re-raised so `ShelterRequirementService.close_requirement()` fails closed with HTTP `503`.

### Pending Alignment Items Before Merging `origin/pradesh`
1. **Shared imports mismatch:** Member 3's files import `app.shared.*`, `app.config.settings`, `app.database.client`, `app.database.collections`, and `app.middleware.auth_middleware` (not present on `main`/M1/M2 yet).
2. **Collection/field mismatch:** Member 3 writes `shelter_requirements` (`category`, `quantity_needed`, `quantity_fulfilled`) while `architecture/03_DATABASE_SCHEMA.md` and Member 2 expect `shelter_requests` (`item_type`, `requested_qty`, `reserved_qty`, `in_transit_qty`, `delivered_qty`).
3. **Dispatched reservation policy:** Confirm whether `status == "DISPATCHED"` (goods in transit) should also block closing a requirement; currently only `ACTIVE` returns `True` to match Member 3's docstring strictly.

## 3. Provided to Member 4 (Handover, OTP & Honest Ledger)
Via `InventoryService` (`app.modules.inventory.service.InventoryService`):
- `apply_dispatch_transition(session, lot_id, reserved_qty, dispatched_qty) -> dict`
  - Atomically moves `reserved_qty -> in_transit_qty` (for `dispatched_qty`) and returns `reserved_qty - dispatched_qty` to `available_qty`.
- `apply_custody_transition(session, lot_id, deltas: dict[str, int]) -> dict`
  - Accepts short keys (`available`, `reserved`, `in_transit`, `delivered`, `unaccounted`, `withdrawn`, `lost`) or full `*_qty` keys.
  - Enforces zero-sum invariant, non-negative guards, and auto-updates lot `status` (`OPEN`/`CLOSED`).
- Parallel-dev fake: `app.modules.inventory.stubs.StubInventoryService`.

## 4. Consumed from Member 3 & Member 4 (Override Hooks)
In `app.modules.inventory.dependencies`:
- Override `get_request_service()` with Member 3's `RequestService` implementing `RequestServiceProtocol.sync_request_counters(...)`.
- Override `get_ledger_service()` with Member 4's `LedgerService` implementing `LedgerServiceProtocol.append_event(...)`.
  - Events emitted by Member 2: `LOT_REGISTERED`, `STOCK_WITHDRAWN`, `STOCK_RESERVED`, `RESERVATION_RELEASED`.

## 5. Provided to Member 3 (Frontend)
Exported reusable React modal:
```jsx
import { ReserveStockModal } from "../../inventory/components/ReserveStockModal";
```
Props: `open`, `onClose`, `onReserved`, `shelterId`, `shelterName`, `shelterRequestId`, `itemType`, `suggestedQty`.
