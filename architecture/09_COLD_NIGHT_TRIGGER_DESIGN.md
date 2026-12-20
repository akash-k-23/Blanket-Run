# 09 — Cold-Night Trigger Design (Weather Urgency & Hysteresis)

> **Purpose:** Automatically elevate blanket and jacket urgency for verified shelters facing cold nights — while preventing flickering alerts (hysteresis), never overriding shelter judgement downward, and remaining reliable when external weather APIs fail.

---

## 1. Weather Provider Strategy (100% Free, Zero API Keys)

| Adapter | Class | When Used | Details |
|---|---|---|---|
| **Open-Meteo Live** | `OpenMeteoAdapter` | Default local demo & production blueprint | `GET https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=temperature_2m&forecast_days=2&timezone=UTC` — completely free, open-source, no API key required. Computes minimum `temperature_2m` over the next 24 hours (upcoming night window). |
| **Local Mock Fixture** | `MockWeatherAdapter` | Pytest, offline venues, deterministic hysteresis demos | Reads per-shelter temps from an in-memory map / local JSON fixture or Admin demo override (`POST /admin/weather/refresh`). Allows simulating `3.0°C → 10.5°C → 10.5°C` or simulated API failure in 5 seconds during judging! |

Both implement a clean Python Protocol:
```python
class WeatherProvider(Protocol):
    provider_name: str
    def fetch_forecast_min_temp_c(self, lat: float, lon: float) -> float: ...
```
Timeout: `8 seconds` via `httpx.Client(timeout=8.0)`. Maximum 1 quick retry on transient network timeout before recording `FAILURE`.

---

## 2. Demo Temperature Thresholds

Configured in `system_settings._id = "cold_night_config"` (defaults shown below):

| Forecast Minimum Temp (°C) | Weather Urgency | Rank | Badge Color (UI) |
|---|---|---|---|
| `temp <= 4.0` | **CRITICAL** | `4` | Red |
| `4.0 < temp <= 8.0` | **HIGH** | `3` | Orange |
| `8.0 < temp <= 12.0` | **MEDIUM** | `2` | Amber / Yellow |
| `temp > 12.0` | **LOW** | `1` | Green / Slate |

Precision note: round `temp_c` to 2 decimal places (`round(temp_c, 2)`) before comparison to avoid floating-point boundary surprises (e.g., `4.0000001`).

---

## 3. Final Urgency & Non-Lowering Rule

```python
URGENCY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}

final_urgency = max(shelter_declared_urgency, current_weather_urgency, key=lambda u: URGENCY_RANK[u])
```

**Guaranteed Invariant:** Weather urgency can **only raise or maintain** `final_urgency`. Even if the forecast is `25°C (LOW)`, if a shelter declared `HIGH` (e.g., sudden influx of homeless guests or broken heater), `final_urgency` remains `HIGH`.

---

## 4. Hysteresis State Machine (Anti-Flap Rule)

- **Escalation (going UP):** **Immediate** on the very first forecast reading.
- **De-escalation (going DOWN):** Requires **two consecutive forecasts agreeing** on the lower urgency level *(ADR-009)*.
- **Unchanged reading:** Clears any pending de-escalation counter.
- **API failure:** Preserves `current_weather_urgency` **AND** leaves `pending_lower_urgency` / `consecutive_lower_count` untouched.

### Exact Transition Logic
```python
def apply_hysteresis(state: dict, candidate: str) -> tuple[str, dict, str]:
    current = state.get("current_weather_urgency")
    pending = state.get("pending_lower_urgency")
    count = state.get("consecutive_lower_count", 0)

    # First-ever successful reading
    if state.get("last_successful_at") is None:
        return candidate, {"pending_lower_urgency": None, "consecutive_lower_count": 0}, "INITIALIZED"

    curr_rank = URGENCY_RANK[current]
    cand_rank = URGENCY_RANK[candidate]

    if cand_rank > curr_rank:
        # Rule: Immediate escalation
        return candidate, {"pending_lower_urgency": None, "consecutive_lower_count": 0}, "ESCALATED_IMMEDIATELY"

    if cand_rank == curr_rank:
        # Clear any pending downgrade
        return current, {"pending_lower_urgency": None, "consecutive_lower_count": 0}, "UNCHANGED"

    # cand_rank < curr_rank (attempting to lower)
    if pending == candidate and count == 1:
        # Rule: Two consecutive forecasts agree -> de-escalate!
        return candidate, {"pending_lower_urgency": None, "consecutive_lower_count": 0}, "DEESCALATED_2_OF_2"

    # First reading at this lower level (or different lower level than pending -> reset to 1)
    return current, {"pending_lower_urgency": candidate, "consecutive_lower_count": 1}, "PENDING_DEESCALATION_1_OF_2"
```

### Worked Example Trace

| Run # | Forecast Min °C | Candidate | Previous Weather | Pending | Action | New Applied Weather |
|---|---|---|---|---|---|---|
| 1 | `15.0°C` | `LOW` | *(none)* | `null` | `INITIALIZED` | `LOW` |
| 2 | `3.5°C` | `CRITICAL` | `LOW` | `null` | `ESCALATED_IMMEDIATELY` | **`CRITICAL`** |
| 3 | *(API timeout)* | *FAIL* | `CRITICAL` | `null` | `PRESERVED_ON_FAILURE` | **`CRITICAL`** |
| 4 | `10.0°C` | `MEDIUM` | `CRITICAL` | `MEDIUM (1/2)` | `PENDING_DEESCALATION_1_OF_2` | **`CRITICAL`** *(held!)* |
| 5 | `10.5°C` | `MEDIUM` | `CRITICAL` | `null` | `DEESCALATED_2_OF_2` | **`MEDIUM`** *(lowered!)* |
| 6 | `6.0°C` | `HIGH` | `MEDIUM` | `null` | `ESCALATED_IMMEDIATELY` | **`HIGH`** |
| 7 | `14.0°C` | `LOW` | `HIGH` | `LOW (1/2)` | `PENDING_DEESCALATION_1_OF_2` | **`HIGH`** *(held!)* |
| 8 | `10.0°C` | `MEDIUM` | `HIGH` | `MEDIUM (1/2)` | `PENDING_DEESCALATION_1_OF_2` *(did not agree with LOW!)* | **`HIGH`** *(held!)* |
| 9 | `9.5°C` | `MEDIUM` | `HIGH` | `null` | `DEESCALATED_2_OF_2` | **`MEDIUM`** *(lowered!)* |

> **Alternative Note (for viva discussion):** If stakeholders ever wanted Run 7 (`LOW`) + Run 8 (`MEDIUM`) to immediately drop to the *safer/higher* of the two lower readings (`MEDIUM`), that alternative rule is easy to explain and justify — our MVP follows the stricter prompt wording ("two consecutive forecasts agreeing").

---

## 5. Failure Handling & Stale Weather Notice

- On fetch failure:
  - Insert `weather_records` document with `status = "FAILURE"`, `error_message`, `applied_weather_urgency = current`, `hysteresis_action = "PRESERVED_ON_FAILURE"`.
  - Increment `shelters.weather_state.consecutive_failures`.
  - Update `last_attempt_at = now` (**DO NOT** update `last_successful_at`!).
  - Do **not** crash the batch job — continue processing all remaining verified shelters!
- Stale calculation (computed dynamically at read time so it's always accurate even if the scheduler stops!):
  ```python
  def is_weather_stale(last_successful_at: datetime | None, stale_hours: int = 6) -> bool:
      if last_successful_at is None:
          return True
      return (datetime.now(timezone.utc) - last_successful_at) >= timedelta(hours=stale_hours)
  ```
- UI Notice:
  - **Shelter dashboard:** Amber notice *"Weather data is stale (last updated 7h ago). Showing last known urgency."*
  - **Donor needs board:** Compact `STALE WEATHER` pill badge beside the urgency badge.
  - **Admin weather monitor:** Highlighted row + failure count + `last_error` tooltip.

---

## 6. Propagation to Shelter Requirements & Ledger

Whenever a verified shelter's `current_weather_urgency` changes (or a shelter updates its `shelter_declared_urgency`):
1. Update `shelters.weather_state`.
2. Recompute and update all `OPEN` / `PARTIALLY_FULFILLED` `shelter_requests` belonging to that shelter:
   - `weather_urgency_snapshot = new_weather_urgency`
   - `final_urgency = max(shelter_declared_urgency, new_weather_urgency)`
   - `final_urgency_rank = URGENCY_RANK[final_urgency]`
3. For each request whose `final_urgency` actually **changed**, append an `URGENCY_CHANGED` event to `ledger_entries` (via `LedgerService.append_event()`).
4. **Never** modify `reservations`, `handovers`, or `inventory_lots` when urgency changes.

---

## 7. Scheduling Architecture

| Environment | Trigger Mechanism | Interval |
|---|---|---|
| Local Dev / Demo | `APScheduler` inside FastAPI (when `ENABLE_LOCAL_SCHEDULER=true`) OR manual CLI `python -m app.jobs.weather_trigger` OR Admin button `POST /admin/weather/refresh` | Every 3 hours (`180` min), configurable |
| AWS SAM Blueprint | `weather_trigger_handler.py` triggered by EventBridge `Schedule: rate(3 hours)` | Every 3 hours |

**Important:** Only **verified** shelters (`verification_status == "VERIFIED"`) are fetched by the scheduled job to avoid wasting API calls on pending or rejected accounts.
