"""Unit tests for Member 3 deterministic Cold-Night urgency engine."""
from __future__ import annotations

import math

import pytest

from app.modules.shelters.urgency_engine import (
    ColdNightThresholds,
    MAX_WEATHER_RISK_SCORE,
    MAX_WIND_ADJUSTMENT,
    calculate_unmet_need_ratio,
    calculate_weather_risk,
    calculate_wind_chill_adjustment,
    evaluate_urgency,
    map_urgency_score_to_level,
)
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel

pytestmark = pytest.mark.shelters


def test_critical_temperature_conditions_trigger_critical_urgency() -> None:
    result = evaluate_urgency(
        quantity_needed=100,
        quantity_fulfilled=0,
        min_forecast_temp_c=4.0,
        temperature_c=6.0,
        apparent_temperature_c=3.0,
        wind_speed_kph=18.0,
        category=ItemCategory.BLANKET,
    )

    assert result.is_cold_night_triggered is True
    assert result.weather_available is True
    assert result.is_weather_stale is False
    assert result.retained_previous_urgency is False
    assert result.urgency_level == UrgencyLevel.CRITICAL
    assert 75.0 <= result.urgency_score <= 100.0


def test_zero_celsius_is_treated_as_valid_critical_measurement() -> None:
    result = evaluate_urgency(
        quantity_needed=50,
        quantity_fulfilled=0,
        min_forecast_temp_c=0.0,
        category=ItemCategory.BLANKET,
    )

    assert result.weather_available is True
    assert result.weather_risk_score == 56.0
    assert result.is_cold_night_triggered is True
    assert result.urgency_level == UrgencyLevel.CRITICAL
    assert result.urgency_score == 80.0


def test_threshold_boundary_temperatures_map_expected_levels() -> None:
    critical = evaluate_urgency(quantity_needed=40, min_forecast_temp_c=5.0)
    high = evaluate_urgency(quantity_needed=40, min_forecast_temp_c=10.0)
    moderate = evaluate_urgency(quantity_needed=40, min_forecast_temp_c=15.0)
    low = evaluate_urgency(quantity_needed=40, min_forecast_temp_c=25.0)

    assert critical.urgency_score == 75.0
    assert critical.urgency_level == UrgencyLevel.CRITICAL
    assert critical.is_cold_night_triggered is True

    assert high.urgency_score == 60.0
    assert high.urgency_level == UrgencyLevel.HIGH
    assert high.is_cold_night_triggered is False

    assert moderate.urgency_score == 40.0
    assert moderate.urgency_level == UrgencyLevel.MODERATE
    assert moderate.is_cold_night_triggered is False

    assert low.urgency_score == 24.0
    assert low.urgency_level == UrgencyLevel.LOW
    assert low.is_cold_night_triggered is False


def test_extreme_cold_clamps_weather_risk_and_total_score_to_bounds() -> None:
    risk = calculate_weather_risk(-20.0)
    assert risk == MAX_WEATHER_RISK_SCORE

    result = evaluate_urgency(
        quantity_needed=100,
        quantity_fulfilled=0,
        min_forecast_temp_c=-20.0,
        temperature_c=-10.0,
        apparent_temperature_c=-25.0,
        wind_speed_kph=60.0,
        category=ItemCategory.BLANKET,
    )
    assert result.wind_chill_adjustment == MAX_WIND_ADJUSTMENT
    assert result.urgency_score == 100.0
    assert result.urgency_level == UrgencyLevel.CRITICAL


def test_wind_and_apparent_temperature_adjustment() -> None:
    assert calculate_wind_chill_adjustment() == 0.0
    assert calculate_wind_chill_adjustment(temperature_c=8.0, apparent_temperature_c=10.0) == 0.0
    assert calculate_wind_chill_adjustment(wind_speed_kph=10.0) == 0.0

    # 3°C gap -> 4.5 pts; 25 km/h wind -> (15/30)*6 = 3.0 pts -> total 7.5
    adj = calculate_wind_chill_adjustment(
        temperature_c=6.0,
        apparent_temperature_c=3.0,
        wind_speed_kph=25.0,
    )
    assert adj == 7.5

    with_wind = evaluate_urgency(
        quantity_needed=50,
        min_forecast_temp_c=8.0,
        temperature_c=6.0,
        apparent_temperature_c=3.0,
        wind_speed_kph=25.0,
    )
    without_wind = evaluate_urgency(
        quantity_needed=50,
        min_forecast_temp_c=8.0,
    )
    assert with_wind.urgency_score > without_wind.urgency_score
    assert round(with_wind.urgency_score - without_wind.urgency_score, 2) == 7.5


def test_unmet_partial_and_fulfilled_requirements() -> None:
    assert calculate_unmet_need_ratio(100, 0) == 1.0
    assert calculate_unmet_need_ratio(100, 50) == 0.5
    assert calculate_unmet_need_ratio(100, 100) == 0.0
    assert calculate_unmet_need_ratio(100, 120) == 0.0
    assert calculate_unmet_need_ratio(0, 0) == 0.0

    unmet = evaluate_urgency(quantity_needed=100, quantity_fulfilled=0, min_forecast_temp_c=6.0)
    partial = evaluate_urgency(quantity_needed=100, quantity_fulfilled=50, min_forecast_temp_c=6.0)
    fulfilled = evaluate_urgency(quantity_needed=100, quantity_fulfilled=100, min_forecast_temp_c=2.0)
    closed = evaluate_urgency(
        quantity_needed=100,
        quantity_fulfilled=10,
        min_forecast_temp_c=2.0,
        status=RequirementStatus.CLOSED,
    )
    zero_needed = evaluate_urgency(quantity_needed=0, quantity_fulfilled=0, min_forecast_temp_c=2.0)

    assert unmet.urgency_score > partial.urgency_score
    assert fulfilled.urgency_score == 0.0
    assert fulfilled.urgency_level == UrgencyLevel.LOW
    assert fulfilled.unmet_need_ratio == 0.0
    assert closed.urgency_score == 0.0
    assert closed.urgency_level == UrgencyLevel.LOW
    assert zero_needed.urgency_score == 0.0
    assert zero_needed.urgency_level == UrgencyLevel.LOW


def test_category_tie_breaker_prefers_blanket_over_jacket() -> None:
    blanket = evaluate_urgency(
        quantity_needed=40,
        min_forecast_temp_c=10.0,
        category=ItemCategory.BLANKET,
    )
    jacket = evaluate_urgency(
        quantity_needed=40,
        min_forecast_temp_c=10.0,
        category=ItemCategory.JACKET,
    )
    assert blanket.category_bonus == 4.0
    assert jacket.category_bonus == 3.0
    assert round(blanket.urgency_score - jacket.urgency_score, 2) == 1.0


def test_missing_forecast_temperature_does_not_become_zero() -> None:
    assert calculate_weather_risk(None) is None

    result = evaluate_urgency(
        quantity_needed=60,
        quantity_fulfilled=0,
        min_forecast_temp_c=None,
    )
    assert result.weather_available is False
    assert result.weather_risk_score is None
    assert result.is_cold_night_triggered is False
    assert result.retained_previous_urgency is False
    assert result.urgency_score == 24.0
    assert result.urgency_level == UrgencyLevel.LOW


def test_missing_weather_retains_previous_urgency_and_marks_stale() -> None:
    result = evaluate_urgency(
        quantity_needed=80,
        quantity_fulfilled=20,
        min_forecast_temp_c=None,
        previous_urgency_score=82.5,
        previous_urgency_level=UrgencyLevel.CRITICAL,
        previous_cold_night_triggered=True,
    )

    assert result.weather_available is False
    assert result.is_weather_stale is True
    assert result.retained_previous_urgency is True
    assert result.urgency_score == 82.5
    assert result.urgency_level == UrgencyLevel.CRITICAL
    assert result.is_cold_night_triggered is True


def test_stale_weather_flag_preserved_when_forecast_present() -> None:
    result = evaluate_urgency(
        quantity_needed=40,
        min_forecast_temp_c=4.0,
        is_weather_stale=True,
    )
    assert result.is_weather_stale is True
    assert result.weather_available is True
    assert result.retained_previous_urgency is False
    assert "stale" in result.reason.lower()


def test_map_urgency_score_boundaries() -> None:
    assert map_urgency_score_to_level(0.0) == UrgencyLevel.LOW
    assert map_urgency_score_to_level(24.99) == UrgencyLevel.LOW
    assert map_urgency_score_to_level(25.0) == UrgencyLevel.MODERATE
    assert map_urgency_score_to_level(49.99) == UrgencyLevel.MODERATE
    assert map_urgency_score_to_level(50.0) == UrgencyLevel.HIGH
    assert map_urgency_score_to_level(74.99) == UrgencyLevel.HIGH
    assert map_urgency_score_to_level(75.0) == UrgencyLevel.CRITICAL
    assert map_urgency_score_to_level(100.0) == UrgencyLevel.CRITICAL


@pytest.mark.parametrize("bad_score", [-0.1, 100.1, math.nan, math.inf, -math.inf])
def test_map_urgency_score_rejects_out_of_range_and_non_finite(bad_score: float) -> None:
    with pytest.raises(ValueError):
        map_urgency_score_to_level(bad_score)


def test_invalid_inputs_and_non_finite_measurements_raise() -> None:
    with pytest.raises(ValueError):
        calculate_unmet_need_ratio(-1, 0)
    with pytest.raises(ValueError):
        calculate_unmet_need_ratio(10, -2)
    with pytest.raises(ValueError):
        calculate_unmet_need_ratio(True, 0)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        calculate_weather_risk(math.nan)
    with pytest.raises(ValueError):
        calculate_weather_risk(math.inf)
    with pytest.raises(ValueError):
        calculate_weather_risk(True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        calculate_wind_chill_adjustment(wind_speed_kph=-5.0)
    with pytest.raises(ValueError):
        calculate_wind_chill_adjustment(temperature_c=math.nan)
    with pytest.raises(ValueError):
        evaluate_urgency(quantity_needed=10, previous_urgency_score=105.0)
    with pytest.raises(ValueError):
        evaluate_urgency(quantity_needed=10, category="scarf")
    with pytest.raises(ValueError):
        evaluate_urgency(quantity_needed=10, status="invalid")
    with pytest.raises(ValueError):
        ColdNightThresholds(critical_temp_c=12.0, high_temp_c=10.0, moderate_temp_c=15.0)


def test_determinism_same_inputs_produce_identical_output() -> None:
    first = evaluate_urgency(
        quantity_needed=90,
        quantity_fulfilled=30,
        min_forecast_temp_c=4.5,
        temperature_c=7.0,
        apparent_temperature_c=4.0,
        wind_speed_kph=16.0,
        category=ItemCategory.JACKET,
    )
    second = evaluate_urgency(
        quantity_needed=90,
        quantity_fulfilled=30,
        min_forecast_temp_c=4.5,
        temperature_c=7.0,
        apparent_temperature_c=4.0,
        wind_speed_kph=16.0,
        category=ItemCategory.JACKET,
    )
    assert first == second
