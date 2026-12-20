"""
Member 3 – Unit tests for OpenMeteoWeatherClient and ShelterWeatherService.
All external HTTP calls are mocked using `respx`; no internet access required.
"""
from __future__ import annotations

import asyncio
from datetime import date

import httpx
import pytest
import respx

from app.config.settings import Settings
from app.modules.shelters.service import (
    BoundedWeatherCache,
    ShelterWeatherService,
    build_weather_cache_key,
)
from app.modules.shelters.weather_client import (
    OpenMeteoWeatherClient,
    WeatherUpstreamError,
)
from app.shared.exceptions import ValidationDomainError

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def _make_settings(*, fallback_to_mock: bool = False, stale_minutes: int = 60) -> Settings:
    return Settings(
        weather_api_base_url=FORECAST_URL,
        weather_archive_api_base_url=ARCHIVE_URL,
        weather_timeout_seconds=2.0,
        weather_stale_threshold_minutes=stale_minutes,
        weather_fallback_to_mock=fallback_to_mock,
    )


def _sample_current_payload() -> dict:
    return {
        "latitude": 28.6139,
        "longitude": 77.2090,
        "current": {
            "time": "2026-12-20T08:30",
            "temperature_2m": 6.2,
            "apparent_temperature": 3.4,
            "relative_humidity_2m": 68,
            "wind_speed_10m": 12.5,
            "weather_code": 3,
        },
    }


def _sample_forecast_payload() -> dict:
    return {
        "daily": {
            "time": [
                "2026-12-20",
                "2026-12-21",
                "2026-12-22",
                "2026-12-23",
                "2026-12-24",
                "2026-12-25",
                "2026-12-26",
            ],
            "weather_code": [3, 71, 2, 45, 1, 2, 0],
            "temperature_2m_max": [12.0, 10.0, 11.0, 13.0, 14.0, 11.0, 15.0],
            "temperature_2m_min": [4.0, 3.0, 5.0, 6.0, 7.0, 4.0, 8.0],
            "wind_speed_10m_max": [14.0, 16.0, 15.0, 10.0, 9.0, 13.0, 8.0],
            "relative_humidity_2m_mean": [68, 72, 65, 70, 60, 66, 58],
        }
    }


def _sample_historical_payload() -> dict:
    return {
        "daily": {
            "time": ["2026-12-10", "2026-12-11", "2026-12-12"],
            "weather_code": [3, 71, 45],
            "temperature_2m_max": [12.0, 11.0, 10.0],
            "temperature_2m_min": [5.0, 3.0, 2.0],
            "temperature_2m_mean": [8.5, 7.0, 6.0],
            "wind_speed_10m_max": [15.0, 17.0, 16.0],
            "relative_humidity_2m_mean": [71, 74, 75],
        }
    }


@pytest.mark.shelters
def test_get_current_weather_success():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(
                return_value=httpx.Response(200, json=_sample_current_payload())
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                result = await service.get_current_weather(28.6139, 77.2090)

        assert result.current.temperature_c == 6.2
        assert result.current.apparent_temperature_c == 3.4
        assert result.current.humidity_pct == 68.0
        assert result.current.wind_speed_kph == 12.5
        assert result.current.weather_code == 3
        assert result.current.condition == "Overcast"
        assert result.units.temperature == "celsius"
        assert result.units.wind_speed == "km/h"
        assert result.units.humidity == "percent"
        assert result.metadata.source == "open_meteo"
        assert result.metadata.is_mock is False
        assert result.metadata.is_cached is False
        assert result.metadata.is_stale is False

    asyncio.run(_run())


@pytest.mark.shelters
def test_current_weather_missing_optional_fields_stay_none():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        payload = {"current": {"temperature_2m": 7.5}}
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(return_value=httpx.Response(200, json=payload))
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                result = await service.get_current_weather(19.0760, 72.8777)

        assert result.current.temperature_c == 7.5
        assert result.current.apparent_temperature_c is None
        assert result.current.humidity_pct is None
        assert result.current.wind_speed_kph is None
        assert result.current.weather_code is None
        assert result.current.condition is None

    asyncio.run(_run())


@pytest.mark.shelters
def test_get_forecast_success():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(
                return_value=httpx.Response(200, json=_sample_forecast_payload())
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                result = await service.get_forecast(28.6139, 77.2090, days=7)

        assert result.forecast_days == 7
        assert len(result.days) == 7
        assert result.days[0].date == date(2026, 12, 20)
        assert result.days[1].condition == "Slight snow fall"
        assert result.days[1].min_temp_c == 3.0
        assert result.days[6].max_temp_c == 15.0
        assert result.metadata.source == "open_meteo"

    asyncio.run(_run())


@pytest.mark.shelters
def test_get_historical_weather_success():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(ARCHIVE_URL).mock(
                return_value=httpx.Response(200, json=_sample_historical_payload())
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                result = await service.get_historical_weather(
                    28.6139,
                    77.2090,
                    date(2026, 12, 10),
                    date(2026, 12, 12),
                )

        assert result.start_date == date(2026, 12, 10)
        assert result.end_date == date(2026, 12, 12)
        assert len(result.days) == 3
        assert result.days[2].avg_temp_c == 6.0
        assert result.days[2].condition == "Fog"
        assert result.metadata.source == "open_meteo"

    asyncio.run(_run())


@pytest.mark.shelters
@pytest.mark.parametrize(
    ("lat", "lon"),
    [
        (91.0, 77.0),
        (-90.1, 77.0),
        (28.0, 181.0),
        (28.0, -180.5),
        (float("nan"), 77.0),
        (28.0, float("inf")),
    ],
)
def test_invalid_coordinates_raise_validation_error(lat: float, lon: float):
    async def _run():
        settings = _make_settings(fallback_to_mock=True)
        async with httpx.AsyncClient() as http_client:
            client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
            service = ShelterWeatherService(weather_client=client, settings=settings)
            with pytest.raises(ValidationDomainError):
                await service.get_current_weather(lat, lon)

    asyncio.run(_run())


@pytest.mark.shelters
def test_invalid_historical_date_range_raises_validation_error():
    async def _run():
        settings = _make_settings(fallback_to_mock=True)
        async with httpx.AsyncClient() as http_client:
            client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
            service = ShelterWeatherService(weather_client=client, settings=settings)
            with pytest.raises(ValidationDomainError):
                await service.get_historical_weather(
                    28.6139,
                    77.2090,
                    date(2026, 12, 20),
                    date(2026, 12, 10),
                )

    asyncio.run(_run())


@pytest.mark.shelters
def test_api_timeout_raises_when_fallback_disabled():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(side_effect=httpx.ReadTimeout("timeout"))
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                with pytest.raises(WeatherUpstreamError) as exc_info:
                    await service.get_current_weather(28.6139, 77.2090)

        assert exc_info.value.status_code == 503
        assert exc_info.value.error_code == "WEATHER_TIMEOUT"

    asyncio.run(_run())


@pytest.mark.shelters
def test_api_connection_error_raises_when_fallback_disabled():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(side_effect=httpx.ConnectError("unreachable"))
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                with pytest.raises(WeatherUpstreamError) as exc_info:
                    await service.get_forecast(28.6139, 77.2090)

        assert exc_info.value.status_code == 503
        assert exc_info.value.error_code == "WEATHER_CONNECTION_ERROR"

    asyncio.run(_run())


@pytest.mark.shelters
def test_unexpected_api_response_raises_when_fallback_disabled():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(
                return_value=httpx.Response(200, json={"unexpected": True})
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                with pytest.raises(WeatherUpstreamError) as exc_info:
                    await service.get_current_weather(28.6139, 77.2090)

        assert exc_info.value.error_code == "WEATHER_INVALID_PAYLOAD"

    asyncio.run(_run())


@pytest.mark.shelters
def test_invalid_json_raises_when_fallback_disabled():
    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(
                return_value=httpx.Response(200, content=b"not-valid-json")
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                with pytest.raises(WeatherUpstreamError) as exc_info:
                    await service.get_current_weather(28.6139, 77.2090)

        assert exc_info.value.error_code == "WEATHER_INVALID_JSON"

    asyncio.run(_run())


@pytest.mark.shelters
def test_cache_returns_cached_entry_and_respects_ttl():
    async def _run():
        now = 100.0
        settings = _make_settings(fallback_to_mock=False, stale_minutes=1)
        cache = BoundedWeatherCache(
            max_entries=10,
            ttl_minutes=1,
            clock=lambda: now,
        )

        with respx.mock() as mock:
            route = mock.get(FORECAST_URL).mock(
                return_value=httpx.Response(200, json=_sample_current_payload())
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(
                    weather_client=client, cache=cache, settings=settings
                )

                first = await service.get_current_weather(28.6139, 77.2090)
                assert first.metadata.is_cached is False
                assert route.call_count == 1

                # Advance 30s -> still fresh within 60s TTL
                now = 130.0
                second = await service.get_current_weather(28.6139, 77.2090)
                assert second.metadata.is_cached is True
                assert second.metadata.cache_age_seconds == 30
                assert route.call_count == 1

                # Advance past 60s TTL -> triggers refresh
                now = 200.0
                third = await service.get_current_weather(28.6139, 77.2090)
                assert third.metadata.is_cached is False
                assert route.call_count == 2

    asyncio.run(_run())


@pytest.mark.shelters
def test_different_coordinates_have_separate_cache_entries():
    key_delhi = build_weather_cache_key("current", 28.6139, 77.2090)
    key_shimla = build_weather_cache_key("current", 31.1048, 77.1734)
    assert key_delhi != key_shimla

    async def _run():
        settings = _make_settings(fallback_to_mock=False)
        cache = BoundedWeatherCache(max_entries=10, ttl_minutes=60)
        with respx.mock() as mock:
            route = mock.get(FORECAST_URL).mock(
                side_effect=[
                    httpx.Response(
                        200,
                        json={"current": {"temperature_2m": 12.0, "weather_code": 0}},
                    ),
                    httpx.Response(
                        200,
                        json={"current": {"temperature_2m": 2.0, "weather_code": 71}},
                    ),
                ]
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(
                    weather_client=client, cache=cache, settings=settings
                )

                shelter_a = await service.get_current_weather(28.6139, 77.2090)
                shelter_b = await service.get_current_weather(31.1048, 77.1734)

                assert route.call_count == 2
                assert shelter_a.current.temperature_c == 12.0
                assert shelter_b.current.temperature_c == 2.0

                # Cached reads remain isolated per shelter
                cached_a = await service.get_current_weather(28.6139, 77.2090)
                cached_b = await service.get_current_weather(31.1048, 77.1734)
                assert route.call_count == 2
                assert cached_a.current.temperature_c == 12.0
                assert cached_b.current.temperature_c == 2.0

    asyncio.run(_run())


@pytest.mark.shelters
def test_mock_fallback_returns_explicitly_labelled_mock_response():
    async def _run():
        settings = _make_settings(fallback_to_mock=True)
        with respx.mock(assert_all_called=True) as mock:
            mock.get(FORECAST_URL).mock(
                return_value=httpx.Response(503, text="service down")
            )
            async with httpx.AsyncClient() as http_client:
                client = OpenMeteoWeatherClient(http_client=http_client, settings=settings)
                service = ShelterWeatherService(weather_client=client, settings=settings)
                result = await service.get_current_weather(28.6139, 77.2090)

        assert result.metadata.source == "mock_fallback"
        assert result.metadata.is_mock is True
        assert result.metadata.is_stale is True
        assert result.metadata.fallback_reason == "WEATHER_HTTP_ERROR"
        assert "mock fallback" in (result.current.condition or "").lower()

    asyncio.run(_run())
