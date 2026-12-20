"""
Member 3 – Tests for ShelterRepository and ShelterWeatherContextService.
Uses lightweight in-memory fakes and `respx`; no MongoDB server, internet, or
Member 1 JWT implementation is required.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pymongo.errors import PyMongoError
import respx

from app.config.settings import Settings
from app.database import collections as col
from app.modules.shelters.models import build_weather_record_document
from app.modules.shelters.repository import ShelterRepository, ShelterRepositoryError
from app.modules.shelters.service import (
    BoundedWeatherCache,
    ShelterWeatherContextService,
    ShelterWeatherService,
)
from app.modules.shelters.weather_client import OpenMeteoWeatherClient
from app.shared.exceptions import ForbiddenError, NotFoundError, ValidationDomainError
from app.shared.schemas import CurrentUser

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def _make_settings(*, fallback_to_mock: bool = False) -> Settings:
    return Settings(
        weather_api_base_url=FORECAST_URL,
        weather_timeout_seconds=2.0,
        weather_stale_threshold_minutes=60,
        weather_fallback_to_mock=fallback_to_mock,
    )


class FakeCursor:
    """Minimal chainable stand-in for PyMongo Cursor."""

    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, field: str, direction: int) -> FakeCursor:
        self._docs.sort(key=lambda d: d.get(field), reverse=direction < 0)
        return self

    def limit(self, count: int) -> FakeCursor:
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class FakeCollection:
    """Minimal in-memory stand-in for PyMongo Collection."""

    def __init__(self, *, fail_with: Exception | None = None) -> None:
        self.docs: list[dict[str, Any]] = []
        self._next_id = 1
        self._fail_with = fail_with

    def _maybe_fail(self) -> None:
        if self._fail_with is not None:
            raise self._fail_with

    def insert_one(self, payload: dict[str, Any]) -> SimpleNamespace:
        self._maybe_fail()
        doc = dict(payload)
        if "_id" not in doc:
            doc["_id"] = f"obj-{self._next_id}"
            self._next_id += 1
        self.docs.append(doc)
        return SimpleNamespace(inserted_id=doc["_id"])

    def find_one(
        self,
        query: dict[str, Any],
        sort: list[tuple[str, int]] | None = None,
    ) -> dict[str, Any] | None:
        self._maybe_fail()
        matches = list(self.find(query))
        if sort:
            for field, direction in reversed(sort):
                matches.sort(key=lambda d: d.get(field), reverse=direction < 0)
        return matches[0] if matches else None

    def find(self, query: dict[str, Any]) -> FakeCursor:
        self._maybe_fail()
        results: list[dict[str, Any]] = []
        for doc in self.docs:
            matched = True
            for key, expected in query.items():
                if isinstance(expected, dict):
                    val = doc.get(key)
                    if "$gte" in expected and (val is None or val < expected["$gte"]):
                        matched = False
                        break
                    if "$lte" in expected and (val is None or val > expected["$lte"]):
                        matched = False
                        break
                elif doc.get(key) != expected:
                    matched = False
                    break
            if matched:
                results.append(dict(doc))
        return FakeCursor(results)


class FakeDatabase:
    """In-memory database exposing only Member 3 collections (fails if others are accessed)."""

    def __init__(self, *, fail_with: Exception | None = None) -> None:
        self._collections = {
            col.SHELTER_REQUIREMENTS: FakeCollection(fail_with=fail_with),
            col.WEATHER_RECORDS: FakeCollection(fail_with=fail_with),
        }

    def __getitem__(self, name: str) -> FakeCollection:
        if name not in self._collections:
            raise AssertionError(f"Member 3 repository must NOT access collection '{name}'")
        return self._collections[name]


class FakeShelterPort:
    """Fake implementing ShelterVerificationPort + optional get_shelter_by_user_id."""

    def __init__(
        self,
        shelters: dict[str, dict[str, Any]],
        user_to_shelter: dict[str, str],
        verified_ids: set[str] | None = None,
    ) -> None:
        self._shelters = shelters
        self._user_to_shelter = user_to_shelter
        self._verified_ids = verified_ids or set()

    def is_shelter_verified(self, shelter_id: str) -> bool:
        return shelter_id in self._verified_ids

    def get_shelter_location(self, shelter_id: str) -> dict[str, Any] | None:
        return self._shelters.get(shelter_id)

    def get_shelter_by_user_id(self, user_id: str) -> str | None:
        return self._user_to_shelter.get(user_id)


def _shelter_user(user_id: str = "u-1") -> CurrentUser:
    return CurrentUser(
        user_id=user_id,
        email=f"{user_id}@shelter.example",
        role="shelter",
        is_verified=True,
    )


def _admin_user() -> CurrentUser:
    return CurrentUser(
        user_id="admin-1",
        email="admin@example",
        role="admin",
        is_verified=True,
    )


@pytest.mark.shelters
def test_repository_saves_and_retrieves_weather_history():
    fake_db = FakeDatabase()
    repo = ShelterRepository(fake_db)  # type: ignore[arg-type]

    base_time = datetime(2026, 12, 18, 8, 0, tzinfo=timezone.utc)
    for offset, temp in enumerate([8.0, 5.0, 3.0]):
        doc = build_weather_record_document(
            shelter_id="sh-1",
            city="Delhi",
            temperature_c=temp,
            feels_like_c=temp - 2.0,
            min_forecast_temp_c=temp - 1.0,
            humidity_pct=65.0 + offset,
            wind_kph=12.0,
            source="open_meteo",
            fetched_at=base_time + timedelta(days=offset),
            is_stale=False,
        )
        saved = repo.save_weather_record(doc)
        assert saved["id"]

    # Record for a different shelter must never leak into sh-1 history
    other_doc = build_weather_record_document(
        shelter_id="sh-2",
        city="Shimla",
        temperature_c=-1.0,
        feels_like_c=-4.0,
        min_forecast_temp_c=-3.0,
        humidity_pct=78.0,
        wind_kph=18.0,
        source="open_meteo",
        fetched_at=base_time + timedelta(days=5),
        is_stale=False,
    )
    repo.save_weather_record(other_doc)

    latest = repo.get_latest_weather_record("sh-1")
    assert latest is not None
    assert latest["temperature_c"] == 3.0
    assert latest["shelter_id"] == "sh-1"

    history = repo.get_weather_history("sh-1", limit=10)
    assert len(history) == 3
    assert [row["temperature_c"] for row in history] == [3.0, 5.0, 8.0]

    windowed = repo.get_weather_history(
        "sh-1",
        start_at=base_time + timedelta(days=1),
        end_at=base_time + timedelta(days=1, hours=12),
    )
    assert len(windowed) == 1
    assert windowed[0]["temperature_c"] == 5.0


@pytest.mark.shelters
def test_repository_failure_raises_sanitized_storage_error():
    failing_db = FakeDatabase(fail_with=PyMongoError("internal mongo connection detail"))
    repo = ShelterRepository(failing_db)  # type: ignore[arg-type]

    doc = build_weather_record_document(
        shelter_id="sh-1",
        city="Delhi",
        temperature_c=6.0,
        feels_like_c=3.0,
        min_forecast_temp_c=4.0,
        humidity_pct=68.0,
        wind_kph=12.0,
        source="open_meteo",
    )
    with pytest.raises(ShelterRepositoryError) as exc_info:
        repo.save_weather_record(doc)
    assert exc_info.value.status_code == 503
    assert "internal mongo" not in exc_info.value.message.lower()

    with pytest.raises(ShelterRepositoryError):
        repo.get_latest_weather_record("sh-1")

    with pytest.raises(ShelterRepositoryError):
        repo.get_weather_history("sh-1")


@pytest.mark.shelters
def test_resolve_context_valid_location_and_persistence():
    async def _run():
        now = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
        port = FakeShelterPort(
            shelters={
                "sh-1": {
                    "shelter_name": "Northside Warm Shelter",
                    "address": "12 Park Road",
                    "city": "Delhi",
                    "state": "Delhi",
                    "postal_code": "110001",
                    "country": "India",
                    "latitude": 28.6139,
                    "longitude": 77.2090,
                    "location_updated_at": now,
                }
            },
            user_to_shelter={"u-1": "sh-1"},
            verified_ids={"sh-1"},
        )
        fake_db = FakeDatabase()
        repo = ShelterRepository(fake_db)  # type: ignore[arg-type]
        settings = _make_settings()

        with respx.mock(assert_all_called=True) as mock:
            route = mock.get(FORECAST_URL).mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "current": {
                            "temperature_2m": 6.0,
                            "apparent_temperature": 3.0,
                            "relative_humidity_2m": 68,
                            "wind_speed_10m": 12.0,
                            "weather_code": 3,
                        }
                    },
                )
            )
            async with httpx.AsyncClient() as http_client:
                weather_service = ShelterWeatherService(
                    weather_client=OpenMeteoWeatherClient(http_client=http_client, settings=settings),
                    cache=BoundedWeatherCache(),
                    settings=settings,
                )
                ctx_service = ShelterWeatherContextService(
                    weather_service=weather_service,
                    shelter_port=port,
                    repository=repo,
                )
                ctx, weather = await ctx_service.get_current_weather_for_user(_shelter_user("u-1"))
                stored = await ctx_service.record_weather_observation(
                    ctx, weather, min_forecast_temp_c=4.0
                )
                history = await ctx_service.get_stored_weather_history(_shelter_user("u-1"))

        sent_params = dict(route.calls[0].request.url.params)
        assert float(sent_params["latitude"]) == pytest.approx(28.6139)
        assert float(sent_params["longitude"]) == pytest.approx(77.2090)
        assert ctx.shelter_id == "sh-1"
        assert ctx.is_verified is True
        assert ctx.location.city == "Delhi"
        assert ctx.location.location_updated_at == now
        assert stored.shelter_id == "sh-1"
        assert stored.temperature_c == 6.0
        assert len(history) == 1
        assert history[0].min_forecast_temp_c == 4.0

    asyncio.run(_run())


@pytest.mark.shelters
def test_missing_shelter_profile_returns_404():
    async def _run():
        port = FakeShelterPort(shelters={}, user_to_shelter={})
        settings = _make_settings()
        weather_service = ShelterWeatherService(settings=settings)
        ctx_service = ShelterWeatherContextService(
            weather_service=weather_service,
            shelter_port=port,
        )
        with pytest.raises(NotFoundError):
            await ctx_service.get_current_weather_for_user(_shelter_user("orphan-user"))

    asyncio.run(_run())


@pytest.mark.shelters
@pytest.mark.parametrize(
    "bad_location",
    [
        {"city": "Delhi"},
        {"city": "Delhi", "latitude": 28.6},
        {"city": "Delhi", "latitude": 99.0, "longitude": 77.2},
        {"city": "Delhi", "latitude": 28.6, "longitude": -190.0},
        {"city": "Delhi", "latitude": float("nan"), "longitude": 77.2},
    ],
)
def test_missing_or_invalid_coordinates_raise_422(bad_location: dict[str, Any]):
    async def _run():
        port = FakeShelterPort(
            shelters={"sh-bad": bad_location},
            user_to_shelter={"u-1": "sh-bad"},
        )
        settings = _make_settings()
        weather_service = ShelterWeatherService(settings=settings)
        ctx_service = ShelterWeatherContextService(
            weather_service=weather_service,
            shelter_port=port,
        )
        with pytest.raises(ValidationDomainError):
            await ctx_service.resolve_shelter_context(_shelter_user("u-1"))

    asyncio.run(_run())


@pytest.mark.shelters
def test_unauthorized_cross_shelter_access_is_forbidden_and_admin_allowed():
    async def _run():
        port = FakeShelterPort(
            shelters={
                "sh-1": {"city": "Delhi", "latitude": 28.6139, "longitude": 77.2090},
                "sh-2": {"city": "Shimla", "latitude": 31.1048, "longitude": 77.1734},
            },
            user_to_shelter={"u-1": "sh-1", "u-2": "sh-2"},
        )
        settings = _make_settings()
        weather_service = ShelterWeatherService(settings=settings)
        ctx_service = ShelterWeatherContextService(
            weather_service=weather_service,
            shelter_port=port,
        )

        with pytest.raises(ForbiddenError):
            await ctx_service.resolve_shelter_context(_shelter_user("u-1"), target_shelter_id="sh-2")

        admin_ctx = await ctx_service.resolve_shelter_context(
            _admin_user(), target_shelter_id="sh-2"
        )
        assert admin_ctx.shelter_id == "sh-2"
        assert admin_ctx.location.city == "Shimla"

    asyncio.run(_run())


@pytest.mark.shelters
def test_different_shelters_receive_weather_for_their_own_coordinates():
    async def _run():
        port = FakeShelterPort(
            shelters={
                "sh-1": {"city": "Delhi", "latitude": 28.6139, "longitude": 77.2090},
                "sh-2": {"city": "Shimla", "latitude": 31.1048, "longitude": 77.1734},
            },
            user_to_shelter={"u-1": "sh-1", "u-2": "sh-2"},
        )
        settings = _make_settings()
        with respx.mock(assert_all_called=True) as mock:
            route = mock.get(FORECAST_URL).mock(
                side_effect=[
                    httpx.Response(200, json={"current": {"temperature_2m": 11.0, "weather_code": 1}}),
                    httpx.Response(200, json={"current": {"temperature_2m": 1.0, "weather_code": 71}}),
                ]
            )
            async with httpx.AsyncClient() as http_client:
                weather_service = ShelterWeatherService(
                    weather_client=OpenMeteoWeatherClient(http_client=http_client, settings=settings),
                    cache=BoundedWeatherCache(),
                    settings=settings,
                )
                ctx_service = ShelterWeatherContextService(
                    weather_service=weather_service,
                    shelter_port=port,
                )
                ctx_1, w_1 = await ctx_service.get_current_weather_for_user(_shelter_user("u-1"))
                ctx_2, w_2 = await ctx_service.get_current_weather_for_user(_shelter_user("u-2"))

        assert route.call_count == 2
        assert ctx_1.shelter_id == "sh-1" and w_1.current.temperature_c == 11.0
        assert ctx_2.shelter_id == "sh-2" and w_2.current.temperature_c == 1.0
        assert float(route.calls[0].request.url.params["latitude"]) == pytest.approx(28.6139)
        assert float(route.calls[1].request.url.params["latitude"]) == pytest.approx(31.1048)

    asyncio.run(_run())
