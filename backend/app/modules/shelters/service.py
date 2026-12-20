"""
Member 3 – Shelter Weather Service & Bounded In-Memory Cache.

Provides reusable, coordinate-aware async weather methods:
- get_current_weather(latitude, longitude)
- get_forecast(latitude, longitude, days=7)
- get_historical_weather(latitude, longitude, start_date, end_date)

Respects WEATHER_STALE_THRESHOLD_MINUTES for cache freshness and
WEATHER_FALLBACK_TO_MOCK for explicit, clearly labelled fallback responses.
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import time
from typing import Any, Callable, Generic, Protocol, TypeVar

from app.config.settings import Settings, get_settings
from app.modules.shelters.models import (
    build_requirement_document,
    build_weather_record_document,
)
from app.modules.shelters.repository import ShelterRepository, ShelterRepositoryError
from app.modules.shelters.schemas import (
    Coordinates,
    CurrentWeatherData,
    CurrentWeatherResponse,
    DailyWeatherItem,
    ForecastResponse,
    HistoricalWeatherResponse,
    PriorityFeedResponse,
    PriorityShelterItem,
    RequirementCreateRequest,
    RequirementListQuery,
    RequirementResponse,
    RequirementUpdateRequest,
    ShelterLocationInfo,
    ShelterWeatherContext,
    StoredWeatherRecord,
    WeatherDataType,
    WeatherMetadata,
)
from app.modules.shelters.urgency_engine import UrgencyEvaluation, evaluate_urgency
from app.modules.shelters.weather_client import (
    OpenMeteoWeatherClient,
    WeatherUpstreamError,
    validate_coordinates,
    validate_date_range,
)
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel, UserRole
from app.shared.exceptions import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationDomainError,
)
from app.shared.interfaces import ShelterVerificationPort
from app.shared.powertools import logger
from app.shared.schemas import CurrentUser

T = TypeVar("T")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def build_weather_cache_key(
    data_type: WeatherDataType,
    latitude: float,
    longitude: float,
    start_date: date | None = None,
    end_date: date | None = None,
    forecast_days: int | None = None,
) -> tuple[str, float, float, str]:
    """
    Build an isolated cache key scoped to shelter coordinates, data type, and date range.
    Rounding to 4 decimal places (~11m precision) keeps distinct shelters separated.
    """
    range_part = ""
    if data_type == "historical" and start_date and end_date:
        range_part = f"{start_date.isoformat()}:{end_date.isoformat()}"
    elif data_type == "forecast" and forecast_days is not None:
        range_part = f"days:{forecast_days}"
    return (data_type, round(latitude, 4), round(longitude, 4), range_part)


@dataclass
class _CacheEntry(Generic[T]):
    value: T
    stored_monotonic: float
    retrieved_at: datetime


class BoundedWeatherCache:
    """
    Simple bounded LRU in-memory cache suitable for local/development use.
    Zero external dependencies (no Redis required).
    """

    def __init__(
        self,
        max_entries: int = 256,
        ttl_minutes: int = 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_entries = max(1, max_entries)
        self._ttl_seconds = max(1, ttl_minutes) * 60
        self._clock = clock
        self._entries: OrderedDict[tuple[str, float, float, str], _CacheEntry[object]] = (
            OrderedDict()
        )

    def get(self, key: tuple[str, float, float, str]) -> tuple[object, int] | None:
        """Return `(cached_value, age_seconds)` if present and within TTL, else None."""
        entry = self._entries.get(key)
        if entry is None:
            return None

        age_seconds = max(0, int(self._clock() - entry.stored_monotonic))
        if age_seconds > self._ttl_seconds:
            self._entries.pop(key, None)
            return None

        self._entries.move_to_end(key)
        return entry.value, age_seconds

    def set(
        self,
        key: tuple[str, float, float, str],
        value: object,
        retrieved_at: datetime | None = None,
    ) -> None:
        """Store an entry, evicting the least recently used entry if at capacity."""
        if key in self._entries:
            self._entries.move_to_end(key)
        self._entries[key] = _CacheEntry(
            value=value,
            stored_monotonic=self._clock(),
            retrieved_at=retrieved_at or _utc_now(),
        )
        while len(self._entries) > self._max_entries:
            self._entries.popitem(last=False)

    def clear(self) -> None:
        """Remove all cached entries."""
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)


def _build_mock_current(
    coords: Coordinates,
    stale_threshold_minutes: int,
    fallback_reason: str,
) -> CurrentWeatherResponse:
    """Explicitly labelled fallback current weather payload (never labelled live)."""
    now = _utc_now()
    return CurrentWeatherResponse(
        coordinates=coords,
        current=CurrentWeatherData(
            temperature_c=6.0,
            apparent_temperature_c=3.0,
            humidity_pct=68.0,
            wind_speed_kph=12.0,
            weather_code=3,
            condition="Overcast (mock fallback)",
            observed_at=now.isoformat(),
        ),
        metadata=WeatherMetadata(
            source="mock_fallback",
            data_type="current",
            retrieved_at=now,
            is_mock=True,
            is_cached=False,
            is_stale=True,
            stale_threshold_minutes=stale_threshold_minutes,
            fallback_reason=fallback_reason,
        ),
    )


def _build_mock_forecast(
    coords: Coordinates,
    forecast_days: int,
    stale_threshold_minutes: int,
    fallback_reason: str,
) -> ForecastResponse:
    """Explicitly labelled fallback forecast payload (never labelled live)."""
    now = _utc_now()
    today = now.date()
    days = [
        DailyWeatherItem(
            date=today + timedelta(days=offset),
            min_temp_c=4.0 + (offset % 3),
            max_temp_c=12.0 + (offset % 3),
            avg_temp_c=8.0 + (offset % 3),
            wind_speed_max_kph=12.0,
            humidity_mean_pct=68.0,
            weather_code=3,
            condition="Overcast (mock fallback)",
        )
        for offset in range(forecast_days)
    ]
    return ForecastResponse(
        coordinates=coords,
        forecast_days=forecast_days,
        days=days,
        metadata=WeatherMetadata(
            source="mock_fallback",
            data_type="forecast",
            retrieved_at=now,
            is_mock=True,
            is_cached=False,
            is_stale=True,
            stale_threshold_minutes=stale_threshold_minutes,
            fallback_reason=fallback_reason,
        ),
    )


def _build_mock_historical(
    coords: Coordinates,
    start_date: date,
    end_date: date,
    stale_threshold_minutes: int,
    fallback_reason: str,
) -> HistoricalWeatherResponse:
    """Explicitly labelled fallback historical payload (never labelled live)."""
    now = _utc_now()
    span_days = (end_date - start_date).days + 1
    days = [
        DailyWeatherItem(
            date=start_date + timedelta(days=offset),
            min_temp_c=5.0 + (offset % 4),
            max_temp_c=13.0 + (offset % 4),
            avg_temp_c=9.0 + (offset % 4),
            wind_speed_max_kph=11.0,
            humidity_mean_pct=65.0,
            weather_code=2,
            condition="Partly cloudy (mock fallback)",
        )
        for offset in range(span_days)
    ]
    return HistoricalWeatherResponse(
        coordinates=coords,
        start_date=start_date,
        end_date=end_date,
        days=days,
        metadata=WeatherMetadata(
            source="mock_fallback",
            data_type="historical",
            retrieved_at=now,
            is_mock=True,
            is_cached=False,
            is_stale=True,
            stale_threshold_minutes=stale_threshold_minutes,
            fallback_reason=fallback_reason,
        ),
    )


class ShelterWeatherService:
    """
    Reusable async weather service for Member 3 shelter modules.
    Delegates HTTP I/O to `OpenMeteoWeatherClient` and enforces bounded coordinate-scoped caching.
    """

    def __init__(
        self,
        weather_client: OpenMeteoWeatherClient | None = None,
        cache: BoundedWeatherCache | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = weather_client or OpenMeteoWeatherClient(settings=self._settings)
        self._cache = (
            cache
            if cache is not None
            else BoundedWeatherCache(
                max_entries=self._settings.weather_cache_max_entries,
                ttl_minutes=self._settings.weather_stale_threshold_minutes,
            )
        )

    async def get_current_weather(
        self,
        latitude: float,
        longitude: float,
    ) -> CurrentWeatherResponse:
        coords = validate_coordinates(latitude, longitude)
        cache_key = build_weather_cache_key("current", coords.latitude, coords.longitude)

        cached = self._cache.get(cache_key)
        if cached is not None:
            cached_response, age_seconds = cached
            assert isinstance(cached_response, CurrentWeatherResponse)
            return cached_response.model_copy(
                update={
                    "metadata": cached_response.metadata.model_copy(
                        update={"is_cached": True, "cache_age_seconds": age_seconds}
                    )
                },
                deep=True,
            )

        try:
            current_data = await self._client.fetch_current_weather(
                coords.latitude, coords.longitude
            )
        except WeatherUpstreamError as exc:
            logger.warning(
                "Falling back or failing current weather fetch",
                extra={
                    "data_type": "current",
                    "error_code": exc.error_code,
                    "fallback_enabled": self._settings.weather_fallback_to_mock,
                },
            )
            if self._settings.weather_fallback_to_mock:
                return _build_mock_current(
                    coords=coords,
                    stale_threshold_minutes=self._settings.weather_stale_threshold_minutes,
                    fallback_reason=exc.error_code,
                )
            raise

        now = _utc_now()
        response = CurrentWeatherResponse(
            coordinates=coords,
            current=current_data,
            metadata=WeatherMetadata(
                source="open_meteo",
                data_type="current",
                retrieved_at=now,
                is_mock=False,
                is_cached=False,
                is_stale=False,
                cache_age_seconds=0,
                stale_threshold_minutes=self._settings.weather_stale_threshold_minutes,
            ),
        )
        self._cache.set(cache_key, response, retrieved_at=now)
        return response

    async def get_forecast(
        self,
        latitude: float,
        longitude: float,
        days: int = 7,
    ) -> ForecastResponse:
        coords = validate_coordinates(latitude, longitude)
        if isinstance(days, bool) or not isinstance(days, int) or not (1 <= days <= 16):
            raise ValidationDomainError("forecast days must be an integer between 1 and 16.")

        cache_key = build_weather_cache_key(
            "forecast",
            coords.latitude,
            coords.longitude,
            forecast_days=days,
        )
        cached = self._cache.get(cache_key)
        if cached is not None:
            cached_response, age_seconds = cached
            assert isinstance(cached_response, ForecastResponse)
            return cached_response.model_copy(
                update={
                    "metadata": cached_response.metadata.model_copy(
                        update={"is_cached": True, "cache_age_seconds": age_seconds}
                    )
                },
                deep=True,
            )

        try:
            forecast_days = await self._client.fetch_forecast(
                coords.latitude, coords.longitude, days=days
            )
        except WeatherUpstreamError as exc:
            logger.warning(
                "Falling back or failing forecast fetch",
                extra={
                    "data_type": "forecast",
                    "error_code": exc.error_code,
                    "fallback_enabled": self._settings.weather_fallback_to_mock,
                },
            )
            if self._settings.weather_fallback_to_mock:
                return _build_mock_forecast(
                    coords=coords,
                    forecast_days=days,
                    stale_threshold_minutes=self._settings.weather_stale_threshold_minutes,
                    fallback_reason=exc.error_code,
                )
            raise

        now = _utc_now()
        response = ForecastResponse(
            coordinates=coords,
            forecast_days=len(forecast_days),
            days=forecast_days,
            metadata=WeatherMetadata(
                source="open_meteo",
                data_type="forecast",
                retrieved_at=now,
                is_mock=False,
                is_cached=False,
                is_stale=False,
                cache_age_seconds=0,
                stale_threshold_minutes=self._settings.weather_stale_threshold_minutes,
            ),
        )
        self._cache.set(cache_key, response, retrieved_at=now)
        return response

    async def get_historical_weather(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> HistoricalWeatherResponse:
        coords = validate_coordinates(latitude, longitude)
        start, end = validate_date_range(start_date, end_date)

        cache_key = build_weather_cache_key(
            "historical",
            coords.latitude,
            coords.longitude,
            start_date=start,
            end_date=end,
        )
        cached = self._cache.get(cache_key)
        if cached is not None:
            cached_response, age_seconds = cached
            assert isinstance(cached_response, HistoricalWeatherResponse)
            return cached_response.model_copy(
                update={
                    "metadata": cached_response.metadata.model_copy(
                        update={"is_cached": True, "cache_age_seconds": age_seconds}
                    )
                },
                deep=True,
            )

        try:
            history_days = await self._client.fetch_historical_weather(
                coords.latitude, coords.longitude, start, end
            )
        except WeatherUpstreamError as exc:
            logger.warning(
                "Falling back or failing historical weather fetch",
                extra={
                    "data_type": "historical",
                    "error_code": exc.error_code,
                    "fallback_enabled": self._settings.weather_fallback_to_mock,
                },
            )
            if self._settings.weather_fallback_to_mock:
                return _build_mock_historical(
                    coords=coords,
                    start_date=start,
                    end_date=end,
                    stale_threshold_minutes=self._settings.weather_stale_threshold_minutes,
                    fallback_reason=exc.error_code,
                )
            raise

        now = _utc_now()
        response = HistoricalWeatherResponse(
            coordinates=coords,
            start_date=start,
            end_date=end,
            days=history_days,
            metadata=WeatherMetadata(
                source="open_meteo",
                data_type="historical",
                retrieved_at=now,
                is_mock=False,
                is_cached=False,
                is_stale=False,
                cache_age_seconds=0,
                stale_threshold_minutes=self._settings.weather_stale_threshold_minutes,
            ),
        )
        self._cache.set(cache_key, response, retrieved_at=now)
        return response


def _build_shelter_location_info(location_data: dict[str, Any]) -> ShelterLocationInfo:
    """Validate port-supplied location metadata while reusing `Coordinates` validation."""
    raw_lat = location_data.get("latitude")
    raw_lon = location_data.get("longitude")
    if raw_lat is None or raw_lon is None:
        raise ValidationDomainError(
            "Shelter location is missing required latitude or longitude coordinates."
        )

    coords = validate_coordinates(raw_lat, raw_lon)
    raw_updated = location_data.get("location_updated_at")
    updated_at: datetime | None = raw_updated if isinstance(raw_updated, datetime) else None

    return ShelterLocationInfo(
        coordinates=coords,
        address=location_data.get("address") if isinstance(location_data.get("address"), str) else None,
        city=location_data.get("city") if isinstance(location_data.get("city"), str) else None,
        state=location_data.get("state") if isinstance(location_data.get("state"), str) else None,
        postal_code=(
            location_data.get("postal_code")
            if isinstance(location_data.get("postal_code"), str)
            else None
        ),
        country=location_data.get("country") if isinstance(location_data.get("country"), str) else None,
        location_updated_at=updated_at,
    )


class ShelterWeatherContextService:
    """
    Authorized weather-context orchestrator bridging Member 1's `ShelterVerificationPort`,
    Member 3's `ShelterRepository`, and Phase 8A's async `ShelterWeatherService`.

    All synchronous port and PyMongo calls are dispatched via `asyncio.to_thread(...)`
    so the async weather service never blocks the event loop.

    Shared-contract note:
    `app.shared.interfaces.ShelterVerificationPort` currently exposes `is_shelter_verified`
    and `get_shelter_location`, but does NOT yet declare `get_shelter_by_user_id`.
    Until Member 1 extends the shared contract, pass `user_shelter_resolver` (or a port
    implementing `get_shelter_by_user_id`) via dependency injection. Member 3 never reads
    or writes Member 1's `shelters` collection directly.
    """

    def __init__(
        self,
        weather_service: ShelterWeatherService,
        shelter_port: ShelterVerificationPort,
        repository: ShelterRepository | None = None,
        user_shelter_resolver: Callable[[str], str | None] | None = None,
    ) -> None:
        self._weather_service = weather_service
        self._shelter_port = shelter_port
        self._repository = repository
        self._user_shelter_resolver = user_shelter_resolver

    async def _resolve_owned_shelter_id(self, user_id: str) -> str | None:
        """Resolve shelter ID owned by `user_id` through an approved port/resolver."""
        if self._user_shelter_resolver is not None:
            return await asyncio.to_thread(self._user_shelter_resolver, user_id)

        lookup_fn = getattr(self._shelter_port, "get_shelter_by_user_id", None)
        if callable(lookup_fn):
            result = await asyncio.to_thread(lookup_fn, user_id)
            if isinstance(result, str):
                return result
            if isinstance(result, dict):
                raw_id = result.get("shelter_id") or result.get("id") or result.get("_id")
                return str(raw_id) if raw_id is not None else None
            return None

        return None

    async def resolve_shelter_context(
        self,
        current_user: CurrentUser,
        target_shelter_id: str | None = None,
    ) -> ShelterWeatherContext:
        """Resolve and authorize a shelter's validated location context for `current_user`."""
        if current_user.role == "admin" and target_shelter_id:
            shelter_id = target_shelter_id
        else:
            owned_shelter_id = await self._resolve_owned_shelter_id(current_user.user_id)
            if owned_shelter_id is None:
                raise NotFoundError("No shelter profile associated with this user.")
            if target_shelter_id is not None and target_shelter_id != owned_shelter_id:
                raise ForbiddenError(
                    "You are not authorized to access another shelter's weather data."
                )
            shelter_id = owned_shelter_id

        location_data = await asyncio.to_thread(
            self._shelter_port.get_shelter_location,
            shelter_id,
        )
        if location_data is None:
            raise NotFoundError("Shelter profile location not found.")

        location_info = _build_shelter_location_info(location_data)
        is_verified = await asyncio.to_thread(
            self._shelter_port.is_shelter_verified,
            shelter_id,
        )
        shelter_name = (
            location_data.get("shelter_name")
            if isinstance(location_data.get("shelter_name"), str)
            else None
        )

        return ShelterWeatherContext(
            shelter_id=shelter_id,
            shelter_name=shelter_name,
            is_verified=bool(is_verified),
            location=location_info,
        )

    async def get_current_weather_for_user(
        self,
        current_user: CurrentUser,
        target_shelter_id: str | None = None,
    ) -> tuple[ShelterWeatherContext, CurrentWeatherResponse]:
        """Resolve the caller's authorized shelter coordinates and fetch current weather."""
        context = await self.resolve_shelter_context(current_user, target_shelter_id)
        coords = context.location.coordinates
        weather = await self._weather_service.get_current_weather(
            coords.latitude, coords.longitude
        )
        return context, weather

    async def get_forecast_for_user(
        self,
        current_user: CurrentUser,
        days: int = 7,
        target_shelter_id: str | None = None,
    ) -> tuple[ShelterWeatherContext, ForecastResponse]:
        """Resolve the caller's authorized shelter coordinates and fetch forecast weather."""
        context = await self.resolve_shelter_context(current_user, target_shelter_id)
        coords = context.location.coordinates
        forecast = await self._weather_service.get_forecast(
            coords.latitude, coords.longitude, days=days
        )
        return context, forecast

    async def get_historical_weather_for_user(
        self,
        current_user: CurrentUser,
        start_date: date,
        end_date: date,
        target_shelter_id: str | None = None,
    ) -> tuple[ShelterWeatherContext, HistoricalWeatherResponse]:
        """Resolve the caller's authorized shelter coordinates and fetch historical weather."""
        context = await self.resolve_shelter_context(current_user, target_shelter_id)
        coords = context.location.coordinates
        history = await self._weather_service.get_historical_weather(
            coords.latitude, coords.longitude, start_date, end_date
        )
        return context, history

    async def record_weather_observation(
        self,
        context: ShelterWeatherContext,
        response: CurrentWeatherResponse,
        *,
        min_forecast_temp_c: float | None = None,
    ) -> StoredWeatherRecord:
        """Persist a normalized weather snapshot into `weather_records` via repository."""
        if self._repository is None:
            raise RuntimeError("ShelterRepository is required to persist weather observations.")

        doc = build_weather_record_document(
            shelter_id=context.shelter_id,
            city=context.location.city or "Unknown",
            temperature_c=response.current.temperature_c,
            feels_like_c=response.current.apparent_temperature_c,
            min_forecast_temp_c=min_forecast_temp_c,
            humidity_pct=response.current.humidity_pct,
            wind_kph=response.current.wind_speed_kph,
            source=response.metadata.source,
            fetched_at=response.metadata.retrieved_at,
            is_stale=response.metadata.is_stale,
            fetch_error=response.metadata.fallback_reason,
        )
        saved = await asyncio.to_thread(self._repository.save_weather_record, doc)
        return StoredWeatherRecord.model_validate(saved)

    async def get_stored_weather_history(
        self,
        current_user: CurrentUser,
        *,
        target_shelter_id: str | None = None,
        limit: int = 30,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> list[StoredWeatherRecord]:
        """Authorize caller access and retrieve persisted `weather_records` history."""
        if self._repository is None:
            raise RuntimeError("ShelterRepository is required to query weather history.")

        context = await self.resolve_shelter_context(current_user, target_shelter_id)
        rows = await asyncio.to_thread(
            self._repository.get_weather_history,
            context.shelter_id,
            limit=limit,
            start_at=start_at,
            end_at=end_at,
        )
        return [StoredWeatherRecord.model_validate(row) for row in rows]


class ReservationCheckPort(Protocol):
    """
    Injectable boundary for Member 2 reservation conflict checks before closing a requirement.

    Member 3 must NEVER query Member 2's `reservations` collection directly.
    When this port is absent or unavailable, `close_requirement()` fails closed with HTTP 503.
    """

    def has_active_reservation(self, requirement_id: str) -> bool:
        """Return True iff an active reservation references `requirement_id`."""
        ...


def _normalize_utc(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    elif isinstance(value, datetime):
        parsed = value
    else:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _to_requirement_response(doc: dict[str, Any]) -> RequirementResponse:
    """Convert a serialized repository document into a validated `RequirementResponse`."""
    needed = int(doc.get("quantity_needed", 0))
    fulfilled = int(doc.get("quantity_fulfilled", 0))
    remaining = max(0, needed - fulfilled)
    created_at = _normalize_utc(doc.get("created_at")) or _utc_now()
    updated_at = _normalize_utc(doc.get("updated_at")) or created_at
    weather_updated_at = _normalize_utc(doc.get("weather_updated_at"))

    return RequirementResponse(
        id=str(doc["id"]),
        shelter_id=str(doc["shelter_id"]),
        category=ItemCategory(doc["category"]),
        quantity_needed=needed,
        quantity_fulfilled=fulfilled,
        quantity_remaining=remaining,
        status=RequirementStatus(doc["status"]),
        urgency_level=UrgencyLevel(doc["urgency_level"]),
        urgency_score=float(doc.get("urgency_score", 0.0)),
        is_cold_night_triggered=bool(doc.get("is_cold_night_triggered", False)),
        is_weather_stale=bool(doc.get("is_weather_stale", False)),
        preferred_condition=doc.get("preferred_condition"),
        notes=doc.get("notes"),
        weather_updated_at=weather_updated_at,
        latest_weather_record_id=doc.get("latest_weather_record_id"),
        created_at=created_at,
        updated_at=updated_at,
    )


class ShelterRequirementService:
    """
    Application service for Member 3 shelter requirements, weather-driven urgency
    recalculation, priority-feed aggregation, and `RequirementPort` operations.

    Boundary guarantees:
    - Uses only `ShelterRepository` for MongoDB persistence (`shelter_requirements`, `weather_records`).
    - Resolves shelter identity and verification strictly through injected ports/resolvers.
    - Fails closed (`503`) if `reservation_port` is unavailable when closing a requirement.
    - Dispatches synchronous repository and port calls via `asyncio.to_thread(...)`.
    """

    def __init__(
        self,
        repository: ShelterRepository,
        shelter_port: ShelterVerificationPort,
        *,
        reservation_port: ReservationCheckPort | None = None,
        user_shelter_resolver: Callable[[str], str | None] | None = None,
        weather_service: ShelterWeatherService | None = None,
    ) -> None:
        self._repository = repository
        self._shelter_port = shelter_port
        self._reservation_port = reservation_port
        self._user_shelter_resolver = user_shelter_resolver
        self._weather_service = weather_service

    async def _resolve_owned_shelter_id(self, user_id: str) -> str | None:
        if self._user_shelter_resolver is not None:
            return await asyncio.to_thread(self._user_shelter_resolver, user_id)

        lookup_fn = getattr(self._shelter_port, "get_shelter_by_user_id", None)
        if callable(lookup_fn):
            result = await asyncio.to_thread(lookup_fn, user_id)
            if isinstance(result, str):
                return result
            if isinstance(result, dict):
                raw_id = result.get("shelter_id") or result.get("id") or result.get("_id")
                return str(raw_id) if raw_id is not None else None
            return None

        return None

    async def _require_shelter_ownership(
        self,
        current_user: CurrentUser,
        target_shelter_id: str | None = None,
        *,
        allow_admin: bool = True,
    ) -> str:
        if allow_admin and current_user.role == UserRole.ADMIN.value:
            if not target_shelter_id:
                raise ValidationDomainError("Admin requests must specify a shelter_id.")
            return target_shelter_id

        if current_user.role != UserRole.SHELTER.value:
            raise ForbiddenError("Only shelter accounts can perform this action.")

        owned_shelter_id = await self._resolve_owned_shelter_id(current_user.user_id)
        if owned_shelter_id is None:
            raise NotFoundError("No shelter profile associated with this user.")

        if target_shelter_id is not None and target_shelter_id != owned_shelter_id:
            raise ForbiddenError("You are not authorized to access another shelter's requirements.")

        return owned_shelter_id

    async def _require_verified_shelter(self, shelter_id: str) -> None:
        try:
            verified = await asyncio.to_thread(self._shelter_port.is_shelter_verified, shelter_id)
        except AppError:
            raise
        except Exception as exc:
            logger.error(
                "Shelter verification lookup failed",
                extra={"error_type": type(exc).__name__},
            )
            raise AppError(
                message="Shelter verification service is currently unavailable.",
                error_code="VERIFICATION_SERVICE_UNAVAILABLE",
                status_code=503,
            ) from exc

        if not verified:
            raise ForbiddenError("Only verified shelters may publish active requirements.")

    def _safe_latest_weather(self, shelter_id: str) -> dict[str, Any] | None:
        try:
            return self._repository.get_latest_weather_record(shelter_id)
        except ShelterRepositoryError:
            logger.warning(
                "Latest weather lookup failed during urgency evaluation; retaining prior urgency",
                extra={"shelter_id": shelter_id},
            )
            return None

    def _evaluate_urgency_with_weather(
        self,
        shelter_id: str,
        *,
        quantity_needed: int,
        quantity_fulfilled: int,
        category: ItemCategory,
        status: RequirementStatus,
        previous_doc: dict[str, Any] | None = None,
    ) -> tuple[UrgencyEvaluation, datetime | None, str | None]:
        latest_weather = self._safe_latest_weather(shelter_id)

        prev_score: float | None = None
        prev_level: UrgencyLevel | None = None
        prev_cold_night: bool | None = None
        prev_updated_at: datetime | None = None
        prev_record_id: str | None = None

        if previous_doc is not None:
            raw_score = previous_doc.get("urgency_score")
            if isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool):
                prev_score = float(raw_score)
            raw_level = previous_doc.get("urgency_level")
            if isinstance(raw_level, str):
                prev_level = UrgencyLevel(raw_level)
            if "is_cold_night_triggered" in previous_doc:
                prev_cold_night = bool(previous_doc.get("is_cold_night_triggered"))
            prev_updated_at = _normalize_utc(previous_doc.get("weather_updated_at"))
            prev_record_id = previous_doc.get("latest_weather_record_id")

        if latest_weather is not None:
            min_forecast = latest_weather.get("min_forecast_temp_c")
            air_temp = latest_weather.get("temperature_c")
            apparent_temp = latest_weather.get("feels_like_c")
            wind_speed = latest_weather.get("wind_kph")
            is_stale = bool(latest_weather.get("is_stale", False))
            weather_updated_at = _normalize_utc(latest_weather.get("fetched_at")) or prev_updated_at
            weather_record_id = latest_weather.get("id") or prev_record_id
        else:
            min_forecast = None
            air_temp = None
            apparent_temp = None
            wind_speed = None
            is_stale = prev_score is not None
            weather_updated_at = prev_updated_at
            weather_record_id = prev_record_id

        evaluation = evaluate_urgency(
            quantity_needed=quantity_needed,
            quantity_fulfilled=quantity_fulfilled,
            min_forecast_temp_c=min_forecast,
            temperature_c=air_temp,
            apparent_temperature_c=apparent_temp,
            wind_speed_kph=wind_speed,
            category=category,
            status=status,
            is_weather_stale=is_stale,
            previous_urgency_score=prev_score,
            previous_urgency_level=prev_level,
            previous_cold_night_triggered=prev_cold_night,
        )
        return evaluation, weather_updated_at, weather_record_id

    async def create_requirement(
        self,
        current_user: CurrentUser,
        payload: RequirementCreateRequest,
    ) -> RequirementResponse:
        """Create a new requirement for the authenticated, verified shelter user."""
        shelter_id = await self._require_shelter_ownership(current_user, allow_admin=False)
        await self._require_verified_shelter(shelter_id)

        evaluation, weather_updated_at, weather_record_id = await asyncio.to_thread(
            self._evaluate_urgency_with_weather,
            shelter_id,
            quantity_needed=payload.quantity_needed,
            quantity_fulfilled=0,
            category=payload.category,
            status=RequirementStatus.OPEN,
        )

        document = build_requirement_document(
            shelter_id=shelter_id,
            category=payload.category,
            quantity_needed=payload.quantity_needed,
            quantity_fulfilled=0,
            status=RequirementStatus.OPEN,
            urgency_level=evaluation.urgency_level,
            urgency_score=evaluation.urgency_score,
            is_cold_night_triggered=evaluation.is_cold_night_triggered,
            is_weather_stale=evaluation.is_weather_stale,
            preferred_condition=payload.preferred_condition,
            notes=payload.notes,
            weather_updated_at=weather_updated_at,
            latest_weather_record_id=weather_record_id,
        )
        saved = await asyncio.to_thread(self._repository.create_requirement, document)
        return _to_requirement_response(saved)

    async def list_requirements(
        self,
        current_user: CurrentUser,
        query: RequirementListQuery | None = None,
    ) -> list[RequirementResponse]:
        """List requirements scoped by role (shelter sees own; admin may filter globally)."""
        effective_query = query or RequirementListQuery()

        if current_user.role == UserRole.ADMIN.value:
            shelter_filter = effective_query.shelter_id
        elif current_user.role == UserRole.SHELTER.value:
            shelter_filter = await self._require_shelter_ownership(
                current_user,
                target_shelter_id=effective_query.shelter_id,
                allow_admin=False,
            )
        else:
            raise ForbiddenError("You are not authorized to list shelter requirements.")

        rows = await asyncio.to_thread(
            self._repository.list_requirements,
            shelter_id=shelter_filter,
            category=effective_query.category,
            status=effective_query.status,
            urgency_level=effective_query.urgency_level,
            limit=effective_query.limit,
        )
        return [_to_requirement_response(row) for row in rows]

    async def get_requirement(
        self,
        current_user: CurrentUser,
        requirement_id: str,
    ) -> RequirementResponse:
        """Retrieve a single requirement with owner or admin authorization."""
        doc = await asyncio.to_thread(self._repository.get_requirement_by_id, requirement_id)
        if doc is None:
            raise NotFoundError("Shelter requirement not found.")

        await self._require_shelter_ownership(
            current_user,
            target_shelter_id=str(doc["shelter_id"]),
        )
        return _to_requirement_response(doc)

    async def update_requirement(
        self,
        current_user: CurrentUser,
        requirement_id: str,
        payload: RequirementUpdateRequest,
    ) -> RequirementResponse:
        """Update requirement fields, validate quantities, and recalculate weather urgency."""
        existing = await asyncio.to_thread(self._repository.get_requirement_by_id, requirement_id)
        if existing is None:
            raise NotFoundError("Shelter requirement not found.")

        shelter_id = await self._require_shelter_ownership(
            current_user,
            target_shelter_id=str(existing["shelter_id"]),
        )

        if payload.status == RequirementStatus.CLOSED:
            raise ValidationDomainError(
                "Use close_requirement to soft-close a requirement safely."
            )

        existing_status = RequirementStatus(existing["status"])
        if existing_status == RequirementStatus.CLOSED:
            raise ConflictError("Closed requirements cannot be modified.")

        new_needed = (
            payload.quantity_needed
            if payload.quantity_needed is not None
            else int(existing["quantity_needed"])
        )
        new_fulfilled = (
            payload.quantity_fulfilled
            if payload.quantity_fulfilled is not None
            else int(existing.get("quantity_fulfilled", 0))
        )
        if new_fulfilled > new_needed:
            raise ValidationDomainError("quantity_fulfilled cannot exceed quantity_needed.")

        if payload.status is not None:
            new_status = payload.status
        elif new_fulfilled >= new_needed:
            new_status = RequirementStatus.FULFILLED
        elif new_fulfilled > 0:
            new_status = RequirementStatus.PARTIALLY_FULFILLED
        else:
            new_status = RequirementStatus.OPEN

        updates: dict[str, Any] = {
            "quantity_needed": new_needed,
            "quantity_fulfilled": new_fulfilled,
            "status": new_status.value,
            "updated_at": _utc_now(),
        }
        if payload.preferred_condition is not None:
            updates["preferred_condition"] = payload.preferred_condition
        if payload.notes is not None:
            updates["notes"] = payload.notes

        updated = await asyncio.to_thread(
            self._repository.update_requirement,
            requirement_id,
            updates,
        )
        if updated is None:
            raise NotFoundError("Shelter requirement not found.")

        needs_recalc = (
            payload.quantity_needed is not None
            or payload.quantity_fulfilled is not None
            or payload.status is not None
            or new_status != existing_status
        )
        if needs_recalc:
            evaluation, weather_updated_at, weather_record_id = await asyncio.to_thread(
                self._evaluate_urgency_with_weather,
                shelter_id,
                quantity_needed=new_needed,
                quantity_fulfilled=new_fulfilled,
                category=ItemCategory(updated["category"]),
                status=new_status,
                previous_doc=existing,
            )
            recalculated = await asyncio.to_thread(
                self._repository.update_requirement_weather_urgency,
                requirement_id,
                urgency_level=evaluation.urgency_level,
                urgency_score=evaluation.urgency_score,
                is_cold_night_triggered=evaluation.is_cold_night_triggered,
                is_weather_stale=evaluation.is_weather_stale,
                weather_updated_at=weather_updated_at,
                latest_weather_record_id=weather_record_id,
            )
            if recalculated is not None:
                updated = recalculated

        return _to_requirement_response(updated)

    async def close_requirement(
        self,
        current_user: CurrentUser,
        requirement_id: str,
    ) -> RequirementResponse:
        """
        Soft-close a requirement after verifying no active reservation exists.

        Fails closed with HTTP 503 if `reservation_port` is missing or unavailable.
        Returns HTTP 409 if an active reservation references the requirement.
        """
        existing = await asyncio.to_thread(self._repository.get_requirement_by_id, requirement_id)
        if existing is None:
            raise NotFoundError("Shelter requirement not found.")

        await self._require_shelter_ownership(
            current_user,
            target_shelter_id=str(existing["shelter_id"]),
        )

        if existing.get("status") == RequirementStatus.CLOSED.value:
            raise ConflictError("Requirement is already closed.")

        if self._reservation_port is None:
            raise AppError(
                message="Reservation verification service is not configured.",
                error_code="RESERVATION_PORT_NOT_CONFIGURED",
                status_code=503,
            )

        try:
            has_active = await asyncio.to_thread(
                self._reservation_port.has_active_reservation,
                requirement_id,
            )
        except AppError:
            raise
        except Exception as exc:
            logger.error(
                "Reservation conflict check failed",
                extra={"error_type": type(exc).__name__},
            )
            raise AppError(
                message="Unable to verify active reservations.",
                error_code="RESERVATION_SERVICE_UNAVAILABLE",
                status_code=503,
            ) from exc

        if has_active:
            raise ConflictError(
                "Cannot close requirement while an active reservation exists."
            )

        closed = await asyncio.to_thread(
            self._repository.soft_close_requirement,
            requirement_id,
        )
        if closed is None:
            raise NotFoundError("Shelter requirement not found.")

        return _to_requirement_response(closed)

    async def recalculate_requirement_urgency(
        self,
        requirement_id: str,
    ) -> RequirementResponse:
        """Re-evaluate and persist weather-driven urgency for an existing requirement."""
        existing = await asyncio.to_thread(self._repository.get_requirement_by_id, requirement_id)
        if existing is None:
            raise NotFoundError("Shelter requirement not found.")

        evaluation, weather_updated_at, weather_record_id = await asyncio.to_thread(
            self._evaluate_urgency_with_weather,
            str(existing["shelter_id"]),
            quantity_needed=int(existing["quantity_needed"]),
            quantity_fulfilled=int(existing.get("quantity_fulfilled", 0)),
            category=ItemCategory(existing["category"]),
            status=RequirementStatus(existing["status"]),
            previous_doc=existing,
        )
        updated = await asyncio.to_thread(
            self._repository.update_requirement_weather_urgency,
            requirement_id,
            urgency_level=evaluation.urgency_level,
            urgency_score=evaluation.urgency_score,
            is_cold_night_triggered=evaluation.is_cold_night_triggered,
            is_weather_stale=evaluation.is_weather_stale,
            weather_updated_at=weather_updated_at,
            latest_weather_record_id=weather_record_id,
        )
        if updated is None:
            raise NotFoundError("Shelter requirement not found.")

        return _to_requirement_response(updated)

    async def get_priority_feed(
        self,
        *,
        city: str | None = None,
        cold_night_only: bool = False,
        limit: int = 50,
    ) -> PriorityFeedResponse:
        """
        Return the deterministic ranked shelter priority feed derived strictly from
        Member 3-owned `shelter_requirements` and `weather_records` collections.

        Raises `ValidationDomainError` (`422`) when a `city` filter is requested but
        no active shelter priority entry has city metadata available from weather records.
        """
        if limit < 1 or limit > 200 or isinstance(limit, bool):
            raise ValidationDomainError("Priority feed limit must be between 1 and 200.")

        normalized_city = city.strip() if city and city.strip() else None

        if normalized_city is not None:
            unfiltered = await asyncio.to_thread(
                self._repository.aggregate_shelter_priorities,
                city=None,
                cold_night_only=cold_night_only,
                limit=200,
            )
            has_city_data = any(
                isinstance(entry.get("city"), str) and entry["city"].strip()
                for entry in unfiltered
            )
            if not has_city_data:
                raise ValidationDomainError(
                    "City filtering is unavailable because weather city data is not yet available."
                )

        rows = await asyncio.to_thread(
            self._repository.aggregate_shelter_priorities,
            city=normalized_city,
            cold_night_only=cold_night_only,
            limit=limit,
        )

        items = [
            PriorityShelterItem(
                shelter_id=str(row["shelter_id"]),
                urgency_score=float(row["urgency_score"]),
                urgency_level=UrgencyLevel(row["urgency_level"]),
                is_cold_night_triggered=bool(row["is_cold_night_triggered"]),
                is_weather_stale=bool(row["is_weather_stale"]),
                active_requirements_count=int(row["active_requirements_count"]),
                total_quantity_needed=int(row["total_quantity_needed"]),
                total_quantity_fulfilled=int(row["total_quantity_fulfilled"]),
                total_quantity_remaining=int(row["total_quantity_remaining"]),
                latest_weather_record_id=row.get("latest_weather_record_id"),
                weather_updated_at=_normalize_utc(row.get("weather_updated_at")),
                min_forecast_temp_c=row.get("min_forecast_temp_c"),
                city=row.get("city"),
            )
            for row in rows
        ]

        return PriorityFeedResponse(
            items=items,
            total=len(items),
            cold_night_only=cold_night_only,
            city_filter=normalized_city,
            generated_at=_utc_now(),
        )

    # --- RequirementPort conformance (sync contract for cross-module callers) ---

    def get_urgency_summary(self, shelter_id: str) -> dict[str, Any]:
        """Return latest urgency_level, urgency_score, and stale-weather flag for a shelter."""
        rows = self._repository.aggregate_shelter_priorities(limit=200)
        match = next((row for row in rows if row.get("shelter_id") == shelter_id), None)
        if match is None:
            latest_weather = self._safe_latest_weather(shelter_id)
            return {
                "shelter_id": shelter_id,
                "urgency_level": UrgencyLevel.LOW.value,
                "urgency_score": 0.0,
                "is_cold_night_triggered": False,
                "is_weather_stale": bool(latest_weather.get("is_stale")) if latest_weather else False,
            }
        return {
            "shelter_id": shelter_id,
            "urgency_level": match["urgency_level"],
            "urgency_score": match["urgency_score"],
            "is_cold_night_triggered": match["is_cold_night_triggered"],
            "is_weather_stale": match["is_weather_stale"],
        }

    def record_fulfillment(self, requirement_id: str, delivered_quantity: int) -> None:
        """Update requirement fulfillment after confirmed two-party handover."""
        if isinstance(delivered_quantity, bool) or not isinstance(delivered_quantity, int) or delivered_quantity <= 0:
            raise ValidationDomainError("delivered_quantity must be a positive integer.")

        existing = self._repository.get_requirement_by_id(requirement_id)
        if existing is None:
            raise NotFoundError("Shelter requirement not found.")

        needed = int(existing["quantity_needed"])
        current_fulfilled = int(existing.get("quantity_fulfilled", 0))
        new_fulfilled = current_fulfilled + delivered_quantity
        if new_fulfilled > needed:
            raise ValidationDomainError("Fulfilled quantity cannot exceed quantity_needed.")

        new_status = (
            RequirementStatus.FULFILLED
            if new_fulfilled >= needed
            else RequirementStatus.PARTIALLY_FULFILLED
        )
        evaluation, weather_updated_at, weather_record_id = self._evaluate_urgency_with_weather(
            str(existing["shelter_id"]),
            quantity_needed=needed,
            quantity_fulfilled=new_fulfilled,
            category=ItemCategory(existing["category"]),
            status=new_status,
            previous_doc=existing,
        )
        self._repository.update_requirement(
            requirement_id,
            {
                "quantity_fulfilled": new_fulfilled,
                "status": new_status.value,
                "urgency_level": evaluation.urgency_level.value,
                "urgency_score": evaluation.urgency_score,
                "is_cold_night_triggered": evaluation.is_cold_night_triggered,
                "is_weather_stale": evaluation.is_weather_stale,
                "weather_updated_at": weather_updated_at,
                "latest_weather_record_id": weather_record_id,
                "updated_at": _utc_now(),
            },
        )
