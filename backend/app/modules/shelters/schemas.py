"""
Member 3 – Pydantic schemas for weather data normalization and Shelter Weather Service.

All measurements include explicit units:
- Temperature: Celsius (°C)
- Wind speed: km/h
- Relative humidity: percentage (%)
"""
from datetime import date as DateType, datetime, timezone
import math
from typing import Literal, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel

WeatherSource = Literal["open_meteo", "mock_fallback"]
WeatherDataType = Literal["current", "forecast", "historical"]


class WeatherUnits(BaseModel):
    """Explicit unit descriptors attached to normalized weather responses."""

    temperature: Literal["celsius"] = "celsius"
    wind_speed: Literal["km/h"] = "km/h"
    humidity: Literal["percent"] = "percent"


class Coordinates(BaseModel):
    """Validated geographic coordinates supplied per shelter."""

    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in decimal degrees")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude in decimal degrees")

    @field_validator("latitude", "longitude", mode="before")
    @classmethod
    def reject_non_finite_and_bool(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Coordinate must be a numeric value, not a boolean")
        if isinstance(value, (int, float)) and not math.isfinite(float(value)):
            raise ValueError("Coordinate must be a finite number")
        return value


class WeatherMetadata(BaseModel):
    """Source provenance, retrieval timestamp, and freshness/cache status."""

    source: WeatherSource
    data_type: WeatherDataType
    retrieved_at: datetime = Field(..., description="UTC timestamp when data was retrieved")
    is_mock: bool = Field(
        default=False,
        description="True when mock fallback data is returned instead of real provider data",
    )
    is_cached: bool = Field(
        default=False,
        description="True when response was served from the bounded in-memory cache",
    )
    is_stale: bool = Field(
        default=False,
        description="True when data is stale or served from fallback due to upstream failure",
    )
    cache_age_seconds: int | None = Field(default=None, ge=0)
    stale_threshold_minutes: int = Field(..., ge=1)
    fallback_reason: str | None = Field(
        default=None,
        description="Sanitized error code explaining why fallback data was returned",
    )


class CurrentWeatherData(BaseModel):
    """Normalized current weather reading (missing optional fields stay None)."""

    temperature_c: float | None = Field(default=None, description="Current air temperature (°C)")
    apparent_temperature_c: float | None = Field(
        default=None,
        description="Apparent / feels-like temperature (°C)",
    )
    humidity_pct: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Relative humidity (%)",
    )
    wind_speed_kph: float | None = Field(
        default=None,
        ge=0.0,
        description="Wind speed at 10m (km/h)",
    )
    weather_code: int | None = Field(default=None, description="Open-Meteo WMO weather code")
    condition: str | None = Field(
        default=None,
        description="Human-readable condition mapped from weather_code",
    )
    observed_at: str | None = Field(
        default=None,
        description="Provider observation timestamp string (UTC when supplied)",
    )


class DailyWeatherItem(BaseModel):
    """Normalized daily weather entry shared by forecast and historical responses."""

    date: DateType = Field(..., description="Calendar date (YYYY-MM-DD)")
    min_temp_c: float | None = Field(default=None, description="Daily minimum temperature (°C)")
    max_temp_c: float | None = Field(default=None, description="Daily maximum temperature (°C)")
    avg_temp_c: float | None = Field(
        default=None,
        description="Daily mean temperature (°C) when supplied by provider",
    )
    wind_speed_max_kph: float | None = Field(
        default=None,
        ge=0.0,
        description="Maximum daily wind speed (km/h)",
    )
    humidity_mean_pct: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Mean daily relative humidity (%)",
    )
    weather_code: int | None = Field(default=None, description="Open-Meteo WMO weather code")
    condition: str | None = Field(
        default=None,
        description="Human-readable condition mapped from weather_code",
    )


class CurrentWeatherResponse(BaseModel):
    """Service response envelope for current shelter weather."""

    coordinates: Coordinates
    current: CurrentWeatherData
    units: WeatherUnits = Field(default_factory=WeatherUnits)
    metadata: WeatherMetadata


class ForecastResponse(BaseModel):
    """Service response envelope for multi-day shelter weather forecast."""

    coordinates: Coordinates
    forecast_days: int = Field(..., ge=1, le=16)
    days: list[DailyWeatherItem]
    units: WeatherUnits = Field(default_factory=WeatherUnits)
    metadata: WeatherMetadata


class HistoricalWeatherResponse(BaseModel):
    """Service response envelope for historical daily shelter weather."""

    coordinates: Coordinates
    start_date: DateType
    end_date: DateType
    days: list[DailyWeatherItem]
    units: WeatherUnits = Field(default_factory=WeatherUnits)
    metadata: WeatherMetadata


class WeatherErrorResponse(BaseModel):
    """Structured error payload for weather integration failures."""

    error_code: str
    message: str
    provider: str = "open_meteo"
    is_retryable: bool = True


class ShelterLocationInfo(BaseModel):
    """Normalized shelter location metadata reusing `Coordinates` validation."""

    coordinates: Coordinates
    address: str | None = Field(default=None, max_length=300)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    country: str | None = Field(default=None, max_length=100)
    location_updated_at: datetime | None = Field(
        default=None,
        description="UTC timestamp when shelter location was last updated",
    )


class ShelterWeatherContext(BaseModel):
    """Authorized shelter context passed into weather fetching and persistence."""

    shelter_id: str = Field(..., min_length=1)
    shelter_name: str | None = None
    is_verified: bool = False
    location: ShelterLocationInfo


class StoredWeatherRecord(BaseModel):
    """Persisted `weather_records` document returned by `ShelterRepository`."""

    id: str | None = None
    shelter_id: str
    city: str
    temperature_c: float | None = None
    feels_like_c: float | None = None
    min_forecast_temp_c: float | None = None
    humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    wind_kph: float | None = Field(default=None, ge=0.0)
    source: WeatherSource
    fetched_at: datetime
    is_stale: bool = False
    fetch_error: str | None = None


class ShelterCurrentWeatherPayload(BaseModel):
    """Response payload bundling authorized shelter context with current weather."""

    context: ShelterWeatherContext
    weather: CurrentWeatherResponse


class ShelterForecastPayload(BaseModel):
    """Response payload bundling authorized shelter context with multi-day forecast."""

    context: ShelterWeatherContext
    forecast: ForecastResponse


class ShelterHistoricalWeatherPayload(BaseModel):
    """Response payload bundling authorized shelter context with historical weather."""

    context: ShelterWeatherContext
    history: HistoricalWeatherResponse


class ShelterStoredHistoryPayload(BaseModel):
    """Response payload bundling authorized shelter context with persisted records."""

    context: ShelterWeatherContext
    records: list[StoredWeatherRecord]


def _reject_bool_int(value: object) -> object:
    if isinstance(value, bool):
        raise ValueError("Quantity must be an integer, not a boolean")
    return value


def _ensure_utc_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (UTC)")
    return value.astimezone(timezone.utc)


class RequirementCreateRequest(BaseModel):
    """Validated payload for creating a shelter requirement."""

    category: ItemCategory
    quantity_needed: int = Field(..., ge=1, description="Requested quantity (must be >= 1)")
    preferred_condition: str | None = Field(default=None, max_length=60)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("quantity_needed", mode="before")
    @classmethod
    def validate_quantity_not_bool(cls, value: object) -> object:
        return _reject_bool_int(value)


class RequirementUpdateRequest(BaseModel):
    """Validated partial update payload for an existing shelter requirement."""

    quantity_needed: int | None = Field(default=None, ge=1)
    quantity_fulfilled: int | None = Field(default=None, ge=0)
    status: RequirementStatus | None = None
    preferred_condition: str | None = Field(default=None, max_length=60)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("quantity_needed", "quantity_fulfilled", mode="before")
    @classmethod
    def validate_quantities_not_bool(cls, value: object) -> object:
        return _reject_bool_int(value)

    @model_validator(mode="after")
    def validate_fulfilled_not_above_needed(self) -> Self:
        if (
            self.quantity_needed is not None
            and self.quantity_fulfilled is not None
            and self.quantity_fulfilled > self.quantity_needed
        ):
            raise ValueError("quantity_fulfilled cannot exceed quantity_needed")
        return self


class UrgencyEvaluationResponse(BaseModel):
    """API-serializable representation of `urgency_engine.UrgencyEvaluation`."""

    urgency_score: float = Field(..., ge=0.0, le=100.0)
    urgency_level: UrgencyLevel
    is_cold_night_triggered: bool
    is_weather_stale: bool
    weather_available: bool
    retained_previous_urgency: bool
    unmet_need_ratio: float = Field(..., ge=0.0, le=1.0)
    weather_risk_score: float | None = Field(default=None, ge=0.0, le=60.0)
    wind_chill_adjustment: float = Field(..., ge=0.0, le=16.0)
    unmet_need_score: float = Field(..., ge=0.0, le=20.0)
    category_bonus: float = Field(..., ge=0.0, le=4.0)
    reason: str


class RequirementResponse(BaseModel):
    """Canonical shelter requirement response model (snake_case, no Mongo `_id`)."""

    id: str = Field(..., min_length=1)
    shelter_id: str = Field(..., min_length=1)
    category: ItemCategory
    quantity_needed: int = Field(..., ge=0)
    quantity_fulfilled: int = Field(..., ge=0)
    quantity_remaining: int = Field(..., ge=0)
    status: RequirementStatus
    urgency_level: UrgencyLevel
    urgency_score: float = Field(..., ge=0.0, le=100.0)
    is_cold_night_triggered: bool = False
    is_weather_stale: bool = False
    preferred_condition: str | None = None
    notes: str | None = None
    weather_updated_at: datetime | None = None
    latest_weather_record_id: str | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("quantity_needed", "quantity_fulfilled", "quantity_remaining", mode="before")
    @classmethod
    def validate_quantities_not_bool(cls, value: object) -> object:
        return _reject_bool_int(value)

    @field_validator("weather_updated_at", "created_at", "updated_at", mode="after")
    @classmethod
    def validate_utc_timestamps(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc_datetime(value)

    @model_validator(mode="after")
    def validate_quantity_consistency(self) -> Self:
        if self.quantity_fulfilled > self.quantity_needed:
            raise ValueError("quantity_fulfilled cannot exceed quantity_needed")
        expected_remaining = self.quantity_needed - self.quantity_fulfilled
        if self.quantity_remaining != expected_remaining:
            raise ValueError("quantity_remaining must equal quantity_needed - quantity_fulfilled")
        return self


class RequirementListQuery(BaseModel):
    """Validated query parameters for listing shelter requirements."""

    shelter_id: str | None = Field(default=None, min_length=1)
    category: ItemCategory | None = None
    status: RequirementStatus | None = None
    urgency_level: UrgencyLevel | None = None
    limit: int = Field(default=100, ge=1, le=500)

    @field_validator("limit", mode="before")
    @classmethod
    def validate_limit_not_bool(cls, value: object) -> object:
        return _reject_bool_int(value)


class PriorityShelterItem(BaseModel):
    """Shelter priority entry derived strictly from Member 3-owned collections."""

    shelter_id: str = Field(..., min_length=1)
    urgency_score: float = Field(..., ge=0.0, le=100.0)
    urgency_level: UrgencyLevel
    is_cold_night_triggered: bool
    is_weather_stale: bool
    active_requirements_count: int = Field(..., ge=0)
    total_quantity_needed: int = Field(..., ge=0)
    total_quantity_fulfilled: int = Field(..., ge=0)
    total_quantity_remaining: int = Field(..., ge=0)
    latest_weather_record_id: str | None = None
    weather_updated_at: datetime | None = None
    min_forecast_temp_c: float | None = None
    city: str | None = None

    @field_validator("weather_updated_at", mode="after")
    @classmethod
    def validate_utc_timestamp(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc_datetime(value)


class PriorityFeedResponse(BaseModel):
    """Ranked shelter priority feed payload based on Member 3 requirements & weather."""

    items: list[PriorityShelterItem]
    total: int = Field(..., ge=0)
    cold_night_only: bool = False
    city_filter: str | None = None
    generated_at: datetime

    @field_validator("generated_at", mode="after")
    @classmethod
    def validate_generated_at_utc(cls, value: datetime) -> datetime:
        checked = _ensure_utc_datetime(value)
        assert checked is not None  # noqa: S101 - non-None input signature
        return checked
