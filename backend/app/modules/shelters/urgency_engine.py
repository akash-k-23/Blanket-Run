"""
Member 3 – Deterministic Cold-Night Trigger urgency scoring engine.

This module is strictly pure: no MongoDB access, no HTTP requests, and no auth logic.

Scoring Model (0.0 – 100.0, deterministic):
- Weather base risk (`0.0–60.0`): piecewise linear from `min_forecast_temp_c` using
  configured Cold-Night thresholds (`critical=5°C`, `high=10°C`, `moderate=15°C` by default).
  Missing temperature stays `None` (never coerced to `0°C`).
- Operational wind/apparent-temperature exposure adjustment (`0.0–16.0`):
  heuristic operational adjustment only (not a physiological or meteorological wind-chill claim).
  - Apparent temperature cooler than air temperature: up to `10.0` pts (`1.5` pts/°C gap).
  - Wind speed above `10 km/h`: up to `6.0` pts (scales linearly to max at `40 km/h`).
  - Missing inputs contribute a neutral `0.0` pts.
- Unmet need score (`0.0–20.0`): `unmet_need_ratio * 20.0`.
- Category priority tie-breaker (`0.0–4.0`): `4.0` for `blanket`, `3.0` for `jacket`
  on active unmet requirements only.

Urgency Level Mapping:
- `score >= 75.0` -> `UrgencyLevel.CRITICAL`
- `score >= 50.0` -> `UrgencyLevel.HIGH`
- `score >= 25.0` -> `UrgencyLevel.MODERATE`
- `score < 25.0`  -> `UrgencyLevel.LOW`

Stale / Missing Weather Retention Policy:
- When `min_forecast_temp_c` is `None` and a previous urgency score is supplied,
  the previous urgency classification and Cold-Night flag are retained rather than cleared,
  and `is_weather_stale` + `retained_previous_urgency` are set to `True`.
- Fulfilled or closed requirements (or `quantity_needed == 0`) always score `0.0` (`LOW`).
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from app.config.settings import get_settings
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel

MAX_WEATHER_RISK_SCORE = 60.0
MAX_WIND_ADJUSTMENT = 16.0
MAX_APPARENT_GAP_ADJUSTMENT = 10.0
MAX_WIND_SPEED_ADJUSTMENT = 6.0
WIND_EXPOSURE_START_KPH = 10.0
WIND_EXPOSURE_FULL_KPH = 40.0
APPARENT_GAP_POINTS_PER_C = 1.5
MAX_UNMET_NEED_SCORE = 20.0
CATEGORY_BONUS_BY_ITEM: dict[ItemCategory, float] = {
    ItemCategory.BLANKET: 4.0,
    ItemCategory.JACKET: 3.0,
}

CRITICAL_SCORE_THRESHOLD = 75.0
HIGH_SCORE_THRESHOLD = 50.0
MODERATE_SCORE_THRESHOLD = 25.0

_EXTREME_COLD_C = -5.0
_FREEZING_C = 0.0
_WARM_BASELINE_OFFSET_C = 10.0


def _validate_non_bool_int(value: int, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer.")
    if value < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return value


def _validate_optional_finite_float(
    value: float | None,
    field_name: str,
    *,
    allow_negative: bool = True,
) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a numeric value.")
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"{field_name} must be a finite number.")
    if not allow_negative and parsed < 0.0:
        raise ValueError(f"{field_name} cannot be negative.")
    return parsed


def _validate_finite_float(value: float, field_name: str) -> float:
    parsed = _validate_optional_finite_float(value, field_name)
    assert parsed is not None  # noqa: S101 - guaranteed by non-None input signature
    return parsed


def _lerp(x: float, x0: float, x1: float, y0: float, y1: float) -> float:
    if x1 == x0:
        return y1
    ratio = (x - x0) / (x1 - x0)
    return y0 + ratio * (y1 - y0)


def _normalize_category(category: ItemCategory | str) -> ItemCategory:
    if isinstance(category, ItemCategory):
        return category
    try:
        return ItemCategory(category)
    except ValueError as exc:
        raise ValueError(f"Unsupported item category: {category!r}.") from exc


def _normalize_status(status: RequirementStatus | str) -> RequirementStatus:
    if isinstance(status, RequirementStatus):
        return status
    try:
        return RequirementStatus(status)
    except ValueError as exc:
        raise ValueError(f"Unsupported requirement status: {status!r}.") from exc


@dataclass(frozen=True)
class ColdNightThresholds:
    """Temperature thresholds (°C) aligned with `app.config.settings.Settings`."""

    critical_temp_c: float = 5.0
    high_temp_c: float = 10.0
    moderate_temp_c: float = 15.0

    def __post_init__(self) -> None:
        critical = _validate_finite_float(self.critical_temp_c, "critical_temp_c")
        high = _validate_finite_float(self.high_temp_c, "high_temp_c")
        moderate = _validate_finite_float(self.moderate_temp_c, "moderate_temp_c")
        if not (critical <= high <= moderate):
            raise ValueError(
                "Thresholds must satisfy critical_temp_c <= high_temp_c <= moderate_temp_c."
            )

    @classmethod
    def from_settings(cls) -> ColdNightThresholds:
        """Load configured Cold-Night temperature thresholds from application settings."""
        settings = get_settings()
        return cls(
            critical_temp_c=settings.cold_night_critical_temp_c,
            high_temp_c=settings.cold_night_high_temp_c,
            moderate_temp_c=settings.cold_night_moderate_temp_c,
        )


@dataclass(frozen=True)
class UrgencyEvaluation:
    """Explainable result emitted by `evaluate_urgency()`."""

    urgency_score: float
    urgency_level: UrgencyLevel
    is_cold_night_triggered: bool
    is_weather_stale: bool
    weather_available: bool
    retained_previous_urgency: bool
    unmet_need_ratio: float
    weather_risk_score: float | None
    wind_chill_adjustment: float
    unmet_need_score: float
    category_bonus: float
    reason: str


def calculate_unmet_need_ratio(
    quantity_needed: int,
    quantity_fulfilled: int = 0,
) -> float:
    """
    Compute the unmet fraction of a shelter requirement in `[0.0, 1.0]`.

    - Returns `0.0` when `quantity_needed == 0` or `quantity_fulfilled >= quantity_needed`.
    - Raises `ValueError` for booleans, non-integers, or negative quantities.
    """
    needed = _validate_non_bool_int(quantity_needed, "quantity_needed")
    fulfilled = _validate_non_bool_int(quantity_fulfilled, "quantity_fulfilled")
    if needed == 0 or fulfilled >= needed:
        return 0.0
    return round((needed - fulfilled) / needed, 6)


def calculate_weather_risk(
    min_forecast_temp_c: float | None,
    *,
    thresholds: ColdNightThresholds | None = None,
) -> float | None:
    """
    Convert minimum forecast temperature (°C) to a deterministic base risk in `[0.0, 60.0]`.

    Returns `None` when `min_forecast_temp_c` is missing (never treats missing data as `0°C`).
    """
    temp = _validate_optional_finite_float(min_forecast_temp_c, "min_forecast_temp_c")
    if temp is None:
        return None

    active = thresholds or ColdNightThresholds.from_settings()
    critical = active.critical_temp_c
    high = active.high_temp_c
    moderate = active.moderate_temp_c
    warm_baseline = moderate + _WARM_BASELINE_OFFSET_C

    if temp <= _EXTREME_COLD_C:
        return MAX_WEATHER_RISK_SCORE
    if temp <= _FREEZING_C:
        score = _lerp(temp, _EXTREME_COLD_C, _FREEZING_C, MAX_WEATHER_RISK_SCORE, 56.0)
    elif temp <= critical:
        score = _lerp(temp, _FREEZING_C, critical, 56.0, 51.0)
    elif temp <= high:
        score = _lerp(temp, critical, high, 51.0, 36.0)
    elif temp <= moderate:
        score = _lerp(temp, high, moderate, 36.0, 16.0)
    elif temp <= warm_baseline:
        score = _lerp(temp, moderate, warm_baseline, 16.0, 0.0)
    else:
        score = 0.0

    return round(max(0.0, min(MAX_WEATHER_RISK_SCORE, score)), 2)


def calculate_wind_chill_adjustment(
    temperature_c: float | None = None,
    apparent_temperature_c: float | None = None,
    wind_speed_kph: float | None = None,
) -> float:
    """
    Compute a deterministic operational exposure adjustment in `[0.0, 16.0]`.

    This is an explicit operational scoring heuristic (not a scientific wind-chill model).
    Missing inputs contribute a neutral `0.0`.
    """
    temp = _validate_optional_finite_float(temperature_c, "temperature_c")
    apparent = _validate_optional_finite_float(apparent_temperature_c, "apparent_temperature_c")
    wind = _validate_optional_finite_float(wind_speed_kph, "wind_speed_kph", allow_negative=False)

    adjustment = 0.0

    if temp is not None and apparent is not None and apparent < temp:
        gap = temp - apparent
        adjustment += min(MAX_APPARENT_GAP_ADJUSTMENT, gap * APPARENT_GAP_POINTS_PER_C)

    if wind is not None and wind > WIND_EXPOSURE_START_KPH:
        wind_span = WIND_EXPOSURE_FULL_KPH - WIND_EXPOSURE_START_KPH
        wind_ratio = min(1.0, (wind - WIND_EXPOSURE_START_KPH) / wind_span)
        adjustment += wind_ratio * MAX_WIND_SPEED_ADJUSTMENT

    return round(max(0.0, min(MAX_WIND_ADJUSTMENT, adjustment)), 2)


def map_urgency_score_to_level(score: float) -> UrgencyLevel:
    """Map a deterministic urgency score in `[0.0, 100.0]` to an `UrgencyLevel`."""
    parsed = _validate_finite_float(score, "score")
    if parsed < 0.0 or parsed > 100.0:
        raise ValueError("score must be between 0.0 and 100.0.")

    if parsed >= CRITICAL_SCORE_THRESHOLD:
        return UrgencyLevel.CRITICAL
    if parsed >= HIGH_SCORE_THRESHOLD:
        return UrgencyLevel.HIGH
    if parsed >= MODERATE_SCORE_THRESHOLD:
        return UrgencyLevel.MODERATE
    return UrgencyLevel.LOW


def evaluate_urgency(
    *,
    quantity_needed: int,
    quantity_fulfilled: int = 0,
    min_forecast_temp_c: float | None = None,
    temperature_c: float | None = None,
    apparent_temperature_c: float | None = None,
    wind_speed_kph: float | None = None,
    category: ItemCategory | str = ItemCategory.BLANKET,
    status: RequirementStatus | str = RequirementStatus.OPEN,
    is_weather_stale: bool = False,
    previous_urgency_score: float | None = None,
    previous_urgency_level: UrgencyLevel | None = None,
    previous_cold_night_triggered: bool | None = None,
    thresholds: ColdNightThresholds | None = None,
) -> UrgencyEvaluation:
    """
    Evaluate a shelter requirement's deterministic Cold-Night urgency (`0.0–100.0`).

    Policies:
    - Validates all quantities, scores, enums, and numeric measurements upfront.
    - Fulfilled/closed requirements or `quantity_needed == 0` return score `0.0` (`LOW`).
    - When `min_forecast_temp_c` is missing and `previous_urgency_score` is provided,
      retains the previous urgency classification and flags `is_weather_stale=True`.
    - When `min_forecast_temp_c` is missing and no previous score exists, evaluates
      demand-only contribution without fabricating a temperature or Cold-Night trigger.
    """
    item_category = _normalize_category(category)
    req_status = _normalize_status(status)
    unmet_ratio = calculate_unmet_need_ratio(quantity_needed, quantity_fulfilled)

    prev_score = _validate_optional_finite_float(previous_urgency_score, "previous_urgency_score")
    if prev_score is not None and (prev_score < 0.0 or prev_score > 100.0):
        raise ValueError("previous_urgency_score must be between 0.0 and 100.0.")

    active_thresholds = thresholds or ColdNightThresholds.from_settings()
    weather_risk = calculate_weather_risk(min_forecast_temp_c, thresholds=active_thresholds)
    wind_adjustment = calculate_wind_chill_adjustment(
        temperature_c=temperature_c,
        apparent_temperature_c=apparent_temperature_c,
        wind_speed_kph=wind_speed_kph,
    )

    weather_available = weather_risk is not None
    temp_for_flag = _validate_optional_finite_float(min_forecast_temp_c, "min_forecast_temp_c")
    cold_night_triggered = (
        temp_for_flag is not None and temp_for_flag <= active_thresholds.critical_temp_c
    )

    if req_status in {RequirementStatus.FULFILLED, RequirementStatus.CLOSED}:
        return UrgencyEvaluation(
            urgency_score=0.0,
            urgency_level=UrgencyLevel.LOW,
            is_cold_night_triggered=cold_night_triggered,
            is_weather_stale=bool(is_weather_stale),
            weather_available=weather_available,
            retained_previous_urgency=False,
            unmet_need_ratio=0.0,
            weather_risk_score=weather_risk,
            wind_chill_adjustment=wind_adjustment,
            unmet_need_score=0.0,
            category_bonus=0.0,
            reason=f"Requirement is {req_status.value}; no active unmet need.",
        )

    if unmet_ratio == 0.0:
        reason = (
            "Requirement has quantity_needed=0; no active unmet need."
            if quantity_needed == 0
            else "Requirement is fully fulfilled; no active unmet need."
        )
        return UrgencyEvaluation(
            urgency_score=0.0,
            urgency_level=UrgencyLevel.LOW,
            is_cold_night_triggered=cold_night_triggered,
            is_weather_stale=bool(is_weather_stale),
            weather_available=weather_available,
            retained_previous_urgency=False,
            unmet_need_ratio=0.0,
            weather_risk_score=weather_risk,
            wind_chill_adjustment=wind_adjustment,
            unmet_need_score=0.0,
            category_bonus=0.0,
            reason=reason,
        )

    if not weather_available and prev_score is not None:
        retained_score = round(prev_score, 2)
        retained_level = (
            previous_urgency_level
            if previous_urgency_level is not None
            else map_urgency_score_to_level(retained_score)
        )
        retained_cold_night = bool(previous_cold_night_triggered)
        return UrgencyEvaluation(
            urgency_score=retained_score,
            urgency_level=retained_level,
            is_cold_night_triggered=retained_cold_night,
            is_weather_stale=True,
            weather_available=False,
            retained_previous_urgency=True,
            unmet_need_ratio=unmet_ratio,
            weather_risk_score=None,
            wind_chill_adjustment=0.0,
            unmet_need_score=round(unmet_ratio * MAX_UNMET_NEED_SCORE, 2),
            category_bonus=CATEGORY_BONUS_BY_ITEM[item_category],
            reason="Weather forecast unavailable; retained previous urgency classification.",
        )

    unmet_score = round(unmet_ratio * MAX_UNMET_NEED_SCORE, 2)
    category_bonus = CATEGORY_BONUS_BY_ITEM[item_category]
    base_weather = weather_risk if weather_risk is not None else 0.0
    total = round(
        max(0.0, min(100.0, base_weather + wind_adjustment + unmet_score + category_bonus)),
        2,
    )
    level = map_urgency_score_to_level(total)

    if not weather_available:
        reason = "Forecast temperature unavailable; scored from unmet demand and available signals."
    elif is_weather_stale:
        reason = "Evaluated using stale weather reading; review data freshness."
    elif cold_night_triggered:
        reason = (
            f"Cold-Night trigger active (forecast low <= {active_thresholds.critical_temp_c}°C)."
        )
    else:
        reason = "Evaluated from current forecast temperature, exposure adjustment, and unmet need."

    return UrgencyEvaluation(
        urgency_score=total,
        urgency_level=level,
        is_cold_night_triggered=cold_night_triggered,
        is_weather_stale=bool(is_weather_stale),
        weather_available=weather_available,
        retained_previous_urgency=False,
        unmet_need_ratio=unmet_ratio,
        weather_risk_score=weather_risk,
        wind_chill_adjustment=wind_adjustment,
        unmet_need_score=unmet_score,
        category_bonus=category_bonus,
        reason=reason,
    )
