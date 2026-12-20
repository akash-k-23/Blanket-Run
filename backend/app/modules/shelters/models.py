"""
Member 3 – MongoDB document shapes and builders for owned collections:
- `shelter_requirements`
- `weather_records`

Do NOT define models or access helpers for Member 1's `shelters` collection here.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, TypedDict

from app.modules.shelters.schemas import WeatherSource
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class ShelterRequirementDocument(TypedDict, total=False):
    _id: Any
    shelter_id: str
    category: str
    quantity_needed: int
    quantity_fulfilled: int
    status: str
    urgency_level: str
    urgency_score: float
    is_cold_night_triggered: bool
    is_weather_stale: bool
    preferred_condition: str | None
    notes: str | None
    weather_updated_at: datetime | None
    latest_weather_record_id: str | None
    created_at: datetime
    updated_at: datetime


class WeatherRecordDocument(TypedDict, total=False):
    _id: Any
    shelter_id: str
    city: str
    temperature_c: float | None
    feels_like_c: float | None
    min_forecast_temp_c: float | None
    humidity_pct: float | None
    wind_kph: float | None
    source: WeatherSource
    fetched_at: datetime
    is_stale: bool
    fetch_error: str | None


def build_requirement_document(
    *,
    shelter_id: str,
    category: ItemCategory | str,
    quantity_needed: int,
    quantity_fulfilled: int = 0,
    status: RequirementStatus | str = RequirementStatus.OPEN,
    urgency_level: UrgencyLevel | str = UrgencyLevel.LOW,
    urgency_score: float = 0.0,
    is_cold_night_triggered: bool = False,
    is_weather_stale: bool = False,
    preferred_condition: str | None = None,
    notes: str | None = None,
    weather_updated_at: datetime | None = None,
    latest_weather_record_id: str | None = None,
    created_at: datetime | None = None,
    updated_at: datetime | None = None,
) -> ShelterRequirementDocument:
    """Build a canonical `shelter_requirements` document aligned with DATABASE_SCHEMA.md §3.8."""
    category_value = category.value if isinstance(category, ItemCategory) else ItemCategory(category).value
    status_value = status.value if isinstance(status, RequirementStatus) else RequirementStatus(status).value
    urgency_value = (
        urgency_level.value if isinstance(urgency_level, UrgencyLevel) else UrgencyLevel(urgency_level).value
    )
    now = utc_now()
    return ShelterRequirementDocument(
        shelter_id=shelter_id,
        category=category_value,
        quantity_needed=quantity_needed,
        quantity_fulfilled=quantity_fulfilled,
        status=status_value,
        urgency_level=urgency_value,
        urgency_score=urgency_score,
        is_cold_night_triggered=is_cold_night_triggered,
        is_weather_stale=is_weather_stale,
        preferred_condition=preferred_condition,
        notes=notes,
        weather_updated_at=weather_updated_at,
        latest_weather_record_id=latest_weather_record_id,
        created_at=created_at or now,
        updated_at=updated_at or now,
    )


def build_weather_record_document(
    *,
    shelter_id: str,
    city: str,
    temperature_c: float | None,
    feels_like_c: float | None,
    min_forecast_temp_c: float | None,
    humidity_pct: float | None,
    wind_kph: float | None,
    source: WeatherSource,
    fetched_at: datetime | None = None,
    is_stale: bool = False,
    fetch_error: str | None = None,
) -> WeatherRecordDocument:
    """Build a canonical `weather_records` document aligned with DATABASE_SCHEMA.md §3.9."""
    return WeatherRecordDocument(
        shelter_id=shelter_id,
        city=city,
        temperature_c=temperature_c,
        feels_like_c=feels_like_c,
        min_forecast_temp_c=min_forecast_temp_c,
        humidity_pct=humidity_pct,
        wind_kph=wind_kph,
        source=source,
        fetched_at=fetched_at or utc_now(),
        is_stale=is_stale,
        fetch_error=fetch_error,
    )


def serialize_mongo_document(doc: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow copy converting `_id` to string `id` for API/service layers."""
    serialized = dict(doc)
    raw_id = serialized.pop("_id", None)
    if raw_id is not None:
        serialized["id"] = str(raw_id)
    return serialized
