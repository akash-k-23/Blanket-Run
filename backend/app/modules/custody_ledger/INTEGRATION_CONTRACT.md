# Handover, OTP & Honest Ledger — Integration Contract (Member 4 / Naveen)

This module is implemented strictly inside Member 4's isolated folders without modifying any
Member 1, Member 2, Member 3, or shared files.

## 1. Provided to All Modules (`LedgerService`)
`app.modules.custody_ledger.service.LedgerService` implements Member 2's exact
`LedgerServiceProtocol`:

```python
ledger_service.append_event(
    session,
    event_type="STOCK_RESERVED",
    actor_user_id=user.user_id,
    actor_role=user.role,
    lot_id=lot_id,
    shelter_id=shelter_id,
    donor_id=donor_id,
    reservation_id=res_id,
    handover_id=None,
    investigation_id=None,
    qty_deltas={"available": -18, "reserved": 18},
    metadata={...},
    correlation_id=correlation_id,
)
```

- Automatically assigns strictly sequential `entry_number` (1, 2, 3, ...) with retry guards.
- Computes canonical SHA-256 `entry_hash` chained to `prev_hash` (`"0" * 64` for genesis).
- Strips any secret/OTP keys defensively before saving.
- Uses `occurred_at` UTC ISO-8601 `Z` string (never BSON Date) for deterministic verification.

## 2. Wiring Steps (Performed During Final Team Merge)

### `backend/app/core/indexes.py`
```python
from app.modules.custody_ledger.repository import ensure_indexes as ensure_custody_ledger_indexes

ensure_custody_ledger_indexes(db)
```

### `backend/app/main.py`
```python
from app.modules.custody_ledger.errors import CustodyLedgerError
from app.modules.custody_ledger.router import router as custody_ledger_router

@app.exception_handler(CustodyLedgerError)
async def handle_custody_ledger_error(request: Request, exc: CustodyLedgerError):
    correlation_id = getattr(request.state, "correlation_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_payload(correlation_id=correlation_id),
    )

app.include_router(custody_ledger_router, prefix=API_V1_PREFIX)
```

### `backend/app/modules/inventory/dependencies.py`
Override `get_ledger_service`:
```python
from app.modules.custody_ledger.repository import LedgerRepository
from app.modules.custody_ledger.service import LedgerService

def get_ledger_service(db: Any = Depends(get_database)) -> LedgerServiceProtocol:
    return LedgerService(LedgerRepository(db))
```

### `backend/app/modules/custody_ledger/dependencies.py`
Override `get_request_service` once Member 3's `RequestService` is merged.

### `backend/requirements.txt`
Add `mangum` under `# m4` if deploying via AWS SAM `handlers/api_handler.py`.

### `backend/.env`
Configure `OTP_SECRET_KEY=<64-hex-random>` (falls back to `JWT_SECRET_KEY` in local dev).

### `frontend/src/App.jsx`
Mount all Member 4 screens inside `<Routes>`:
```jsx
import {
  HandoverDetailPage,
  ShelterIncomingPage,
  AdminInvestigationsPage,
  AdminInvestigationDetailPage,
  AdminLedgerPage,
  AdminSlaOverduePage,
} from "./features/custody_ledger";
```
Routes:
- `/handovers/:id` (`DONOR`, `SHELTER`, `ADMIN`)
- `/shelter/incoming` (`SHELTER`)
- `/admin/investigations` (`ADMIN`)
- `/admin/investigations/:id` (`ADMIN`)
- `/admin/ledger` (`ADMIN`)
- `/admin/sla-overdue` (`ADMIN`)
