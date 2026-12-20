# Identity & Verification — Integration Contract

## 1. Required from Member 2 (Shared Database Infrastructure)

Member 1 does **not** create a `MongoClient` or initialize a competing database connection.

Provide:

### `backend/app/core/database.py`
```python
from pymongo.database import Database

def get_db() -> Database:
    """Return the shared PyMongo Database instance (or yield it as a generator)."""
```

`app.modules.identity.dependencies.get_database` delegates directly to `app.core.database.get_db` and supports either a plain return or a generator (`yield db`). Until `app.core.database` exists, endpoints return HTTP `503` with error code `DATABASE_NOT_CONFIGURED`.

### `backend/app/core/indexes.py`
Call Member 1's index initializer during application startup:
```python
from app.modules.identity.repository import ensure_indexes as ensure_identity_indexes

ensure_identity_indexes(db)
```

Indexes registered by `ensure_indexes(db)`:
- `users`: `{ email: 1 }` (`unique: true`), `{ role: 1, is_active: 1 }`
- `donors`: `{ user_id: 1 }` (`unique: true`), `{ verification_status: 1 }`
- `shelters`: `{ user_id: 1 }` (`unique: true`), `{ verification_status: 1, "weather_state.current_weather_urgency": 1 }`, `{ city: 1, verification_status: 1 }`

### Optional Read-Only Setting (`system_settings`)
- Document `_id: "policy_config"` with boolean field `require_donor_verification` (defaults to `True` if missing).

---

## 2. Provided by Member 1 (for M2, M3, M4)

Via `IdentityService` (`app.modules.identity.service.IdentityService`):
- `get_shelter_verified_or_raise(shelter_id: str) -> ShelterSummary` (`404 NOT_FOUND` or `403 SHELTER_NOT_VERIFIED`)
- `get_donor_verified_or_raise(donor_id: str) -> DonorSummary` (`404 NOT_FOUND` or `403 DONOR_NOT_VERIFIED` when policy enabled)
- `get_all_verified_shelters() -> list[ShelterLocation]`

Via FastAPI dependencies (`app.modules.identity.dependencies`):
- `get_current_user` -> `CurrentUser`
- `require_role(*allowed_roles)` -> `CurrentUser`
- `require_verified_shelter` -> `ShelterSummary`
- `require_verified_donor` -> `DonorSummary`
