"""
Member 3 – Asynchronous Open-Meteo Weather Client.

Uses the already-installed `httpx` library with strict timeouts,
coordinate validation, WMO weather code mapping, and structured error handling.
Never logs or exposes API credentials.
"""
from __future__ import annotations

from datetime import date
import math
from typing import Any

import httpx

from app.config.settings import Settings, get_settings
from app.modules.shelters.schemas import (
    Coordinates,
    CurrentWeatherData,
    DailyWeatherItem,
)
from app.shared.exceptions import AppError, ValidationDomainError
from app.shared.powertools import logger

# Documented Open-Meteo WMO Weather Interpretation Codes (WW).
# https://open-meteo.com/en/docs
WMO_WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

CURRENT_FIELDS = (
    "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code"
)
FORECAST_DAILY_FIELDS = (
    "weather_code,temperature_2m_max,temperature_2m_min,"
    "wind_speed_10m_max,relative_humidity_2m_mean"
)
HISTORICAL_DAILY_FIELDS = (
    "weather_code,temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
    "wind_speed_10m_max,relative_humidity_2m_mean"
)


class WeatherUpstreamError(AppError):
    """Typed error raised when the external weather provider fails or returns invalid data."""

    def __init__(
        self,
        message: str,
        error_code: str = "WEATHER_SERVICE_UNAVAILABLE",
        status_code: int = 503,
        is_retryable: bool = True,
    ):
        super().__init__(message=message, error_code=error_code, status_code=status_code)
        self.is_retryable = is_retryable


def map_weather_code(code: int | None) -> str | None:
    """Map an Open-Meteo WMO integer weather code to a human-readable condition."""
    if code is None:
        return None
    return WMO_WEATHER_CODES.get(code, "Unknown condition")


def validate_coordinates(latitude: float, longitude: float) -> Coordinates:
    """Validate latitude/longitude bounds and reject booleans or non-finite floats."""
    try:
        return Coordinates(latitude=latitude, longitude=longitude)
    except Exception as exc:
        raise ValidationDomainError(
            "Invalid shelter coordinates: latitude must be in [-90, 90] "
            "and longitude must be in [-180, 180]."
        ) from exc


def validate_date_range(start_date: date, end_date: date) -> tuple[date, date]:
    """Validate that historical start_date is not after end_date."""
    if start_date > end_date:
        raise ValidationDomainError(
            "Invalid date range: start_date cannot be later than end_date."
        )
    return start_date, end_date


def _safe_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _safe_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_pct(value: Any) -> float | None:
    parsed = _safe_float(value)
    if parsed is None:
        return None
    if 0.0 <= parsed <= 100.0:
        return parsed
    return None


def _safe_non_negative_float(value: Any) -> float | None:
    parsed = _safe_float(value)
    if parsed is None or parsed < 0.0:
        return None
    return parsed


def _get_indexed_value(mapping: dict[str, Any], key: str, idx: int) -> Any:
    series = mapping.get(key)
    if not isinstance(series, list) or idx >= len(series):
        return None
    return series[idx]


# Optional process-level shared httpx.AsyncClient lifecycle helpers for FastAPI lifespan.
_shared_http_client: httpx.AsyncClient | None = None


def get_shared_http_client(timeout_seconds: float | None = None) -> httpx.AsyncClient:
    """Return a lazily initialized shared `httpx.AsyncClient` for connection reuse."""
    global _shared_http_client
    if _shared_http_client is None or _shared_http_client.is_closed:
        timeout = (
            timeout_seconds
            if timeout_seconds is not None
            else get_settings().weather_timeout_seconds
        )
        _shared_http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            headers={"Accept": "application/json"},
        )
    return _shared_http_client


async def close_shared_http_client() -> None:
    """Close the shared `httpx.AsyncClient` cleanly during application shutdown."""
    global _shared_http_client
    if _shared_http_client is not None and not _shared_http_client.is_closed:
        await _shared_http_client.aclose()
    _shared_http_client = None


class OpenMeteoWeatherClient:
    """
    Async client wrapping Open-Meteo Forecast and Historical Archive endpoints.

    Prefer passing a shared `httpx.AsyncClient` (e.g., via FastAPI lifespan or tests),
    or use `async with OpenMeteoWeatherClient() as client:` to ensure clean teardown.
    """

    def __init__(
        self,
        http_client: httpx.AsyncClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._external_client = http_client is not None
        self._client = http_client

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self._settings.weather_timeout_seconds),
                headers={"Accept": "application/json"},
            )
            self._external_client = False
        return self._client

    async def aclose(self) -> None:
        """Close the internal HTTP client if owned by this instance."""
        if not self._external_client and self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> OpenMeteoWeatherClient:
        self._get_client()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.aclose()

    async def _request_json(
        self,
        url: str,
        params: dict[str, Any],
        operation: str,
    ) -> dict[str, Any]:
        client = self._get_client()
        timeout = httpx.Timeout(self._settings.weather_timeout_seconds)

        try:
            response = await client.get(url, params=params, timeout=timeout)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            logger.warning(
                "Weather provider request timed out",
                extra={"provider": "open_meteo", "operation": operation},
            )
            raise WeatherUpstreamError(
                message="Weather service timed out while fetching data.",
                error_code="WEATHER_TIMEOUT",
                is_retryable=True,
            ) from exc
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            logger.warning(
                "Weather provider returned HTTP error",
                extra={
                    "provider": "open_meteo",
                    "operation": operation,
                    "upstream_status": status_code,
                },
            )
            raise WeatherUpstreamError(
                message=f"Weather service returned an unexpected status ({status_code}).",
                error_code="WEATHER_HTTP_ERROR",
                is_retryable=status_code >= 500 or status_code == 429,
            ) from exc
        except httpx.RequestError as exc:
            logger.warning(
                "Weather provider connection failed",
                extra={
                    "provider": "open_meteo",
                    "operation": operation,
                    "error_type": type(exc).__name__,
                },
            )
            raise WeatherUpstreamError(
                message="Unable to reach weather service.",
                error_code="WEATHER_CONNECTION_ERROR",
                is_retryable=True,
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            logger.warning(
                "Weather provider returned invalid JSON",
                extra={"provider": "open_meteo", "operation": operation},
            )
            raise WeatherUpstreamError(
                message="Weather service returned malformed JSON.",
                error_code="WEATHER_INVALID_JSON",
                is_retryable=True,
            ) from exc

        if not isinstance(payload, dict):
            raise WeatherUpstreamError(
                message="Weather service returned an unexpected response structure.",
                error_code="WEATHER_INVALID_PAYLOAD",
                is_retryable=True,
            )
        return payload

    async def fetch_current_weather(
        self,
        latitude: float,
        longitude: float,
    ) -> CurrentWeatherData:
        """Fetch and normalize current weather conditions for the given coordinates."""
        coords = validate_coordinates(latitude, longitude)
        params = {
            "latitude": coords.latitude,
            "longitude": coords.longitude,
            "current": CURRENT_FIELDS,
            "wind_speed_unit": "kmh",
            "timezone": "UTC",
        }
        payload = await self._request_json(
            url=self._settings.weather_api_base_url,
            params=params,
            operation="current",
        )
        return self._normalize_current(payload)

    async def fetch_forecast(
        self,
        latitude: float,
        longitude: float,
        days: int = 7,
    ) -> list[DailyWeatherItem]:
        """Fetch and normalize a multi-day daily forecast (default: 7 days)."""
        coords = validate_coordinates(latitude, longitude)
        if isinstance(days, bool) or not isinstance(days, int) or not (1 <= days <= 16):
            raise ValidationDomainError("forecast days must be an integer between 1 and 16.")

        params = {
            "latitude": coords.latitude,
            "longitude": coords.longitude,
            "daily": FORECAST_DAILY_FIELDS,
            "forecast_days": days,
            "wind_speed_unit": "kmh",
            "timezone": "UTC",
        }
        payload = await self._request_json(
            url=self._settings.weather_api_base_url,
            params=params,
            operation="forecast",
        )
        return self._normalize_daily(payload, operation="forecast")

    async def fetch_historical_weather(
        self,
        latitude: float,
        longitude: float,
        start_date: date,
        end_date: date,
    ) -> list[DailyWeatherItem]:
        """Fetch and normalize historical daily weather via Open-Meteo archive API."""
        coords = validate_coordinates(latitude, longitude)
        start, end = validate_date_range(start_date, end_date)

        params = {
            "latitude": coords.latitude,
            "longitude": coords.longitude,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "daily": HISTORICAL_DAILY_FIELDS,
            "wind_speed_unit": "kmh",
            "timezone": "UTC",
        }
        payload = await self._request_json(
            url=self._settings.weather_archive_api_base_url,
            params=params,
            operation="historical",
        )
        return self._normalize_daily(payload, operation="historical")

    def _normalize_current(self, payload: dict[str, Any]) -> CurrentWeatherData:
        current = payload.get("current")
        if not isinstance(current, dict):
            raise WeatherUpstreamError(
                message="Weather response is missing the 'current' object.",
                error_code="WEATHER_INVALID_PAYLOAD",
                is_retryable=True,
            )

        weather_code = _safe_int(current.get("weather_code"))
        observed_raw = current.get("time")
        observed_at = observed_raw if isinstance(observed_raw, str) else None

        return CurrentWeatherData(
            temperature_c=_safe_float(current.get("temperature_2m")),
            apparent_temperature_c=_safe_float(current.get("apparent_temperature")),
            humidity_pct=_safe_pct(current.get("relative_humidity_2m")),
            wind_speed_kph=_safe_non_negative_float(current.get("wind_speed_10m")),
            weather_code=weather_code,
            condition=map_weather_code(weather_code),
            observed_at=observed_at,
        )

    def _normalize_daily(
        self,
        payload: dict[str, Any],
        operation: str,
    ) -> list[DailyWeatherItem]:
        daily = payload.get("daily")
        if not isinstance(daily, dict):
            raise WeatherUpstreamError(
                message=f"Weather {operation} response is missing the 'daily' object.",
                error_code="WEATHER_INVALID_PAYLOAD",
                is_retryable=True,
            )

        raw_dates = daily.get("time")
        if not isinstance(raw_dates, list) or len(raw_dates) == 0:
            raise WeatherUpstreamError(
                message=f"Weather {operation} response is missing daily date entries.",
                error_code="WEATHER_INVALID_PAYLOAD",
                is_retryable=True,
            )

        items: list[DailyWeatherItem] = []
        for idx, raw_date in enumerate(raw_dates):
            if not isinstance(raw_date, str):
                raise WeatherUpstreamError(
                    message=f"Weather {operation} response contains an invalid date value.",
                    error_code="WEATHER_INVALID_PAYLOAD",
                    is_retryable=True,
                )
            try:
                parsed_date = date.fromisoformat(raw_date)
            except ValueError as exc:
                raise WeatherUpstreamError(
                    message=f"Weather {operation} response contains an unparseable date.",
                    error_code="WEATHER_INVALID_PAYLOAD",
                    is_retryable=True,
                ) from exc

            code = _safe_int(_get_indexed_value(daily, "weather_code", idx))
            avg_temp = _safe_float(_get_indexed_value(daily, "temperature_2m_mean", idx))

            items.append(
                DailyWeatherItem(
                    date=parsed_date,
                    min_temp_c=_safe_float(_get_indexed_value(daily, "temperature_2m_min", idx)),
                    max_temp_c=_safe_float(_get_indexed_value(daily, "temperature_2m_max", idx)),
                    avg_temp_c=avg_temp,
                    wind_speed_max_kph=_safe_non_negative_float(
                        _get_indexed_value(daily, "wind_speed_10m_max", idx)
                    ),
                    humidity_mean_pct=_safe_pct(
                        _get_indexed_value(daily, "relative_humidity_2m_mean", idx)
                    ),
                    weather_code=code,
                    condition=map_weather_code(code),
                )
            )

        return items
