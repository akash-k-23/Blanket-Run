"""
Member 3 – Route-level tests for authenticated Shelter Weather API endpoints.
Uses `FastAPI.dependency_overrides` with fake `CurrentUser`, fake `ShelterVerificationPort`,
in-memory `ShelterRepository`, and `respx` (no MongoDB, live API, or real JWT required).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
import pytest
import respx

from app.config.settings import Settings
from app.middleware.auth_middleware import get_current_user
from app.middleware.error_handler import register_exception_handlers
from app.modules.shelters.models import build_weather_record_document
from app.modules.shelters.repository import ShelterRepository
from app.modules.shelters.router import get_weather_context_service, router as shelters_router
from app.modules.shelters.service import (
    BoundedWeatherCache,
    ShelterWeatherContextService,
    ShelterWeatherService,
)
from app.modules.shelters.weather_client import OpenMeteoWeatherClient
from app.shared.schemas import CurrentUser
from tests.shelters.test_weather_context_and_repo import FakeDatabase, FakeShelterPort

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def _make_settings(*, fallback_to_mock: bool = False) -> Settings:
    return Settings(
        weather_api_base_url=FORECAST_URL,
        weather_archive_api_base_url=ARCHIVE_URL,
        weather_timeout_seconds=2.0,
        weather_stale_threshold_minutes=60,
        weather_fallback_to_mock=fallback_to_mock,
    )


def _create_test_app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(shelters_router, prefix="/api/v1")
    return app


def _build_context_service(
    *,
    shelters: dict[str, dict[str, Any]],
    user_to_shelter: dict[str, str],
    verified_ids: set[str] | None = None,
    fallback_to_mock: bool = False,
    seed_records: list[dict[str, Any]] | None = None,
) -> ShelterWeatherContextService:
    settings = _make_settings(fallback_to_mock=fallback_to_mock)
    fake_db = FakeDatabase()
    repo = ShelterRepository(fake_db)  # type: ignore[arg-type]
    for record in seed_records or []:
        repo.save_weather_record(record)  # type: ignore[arg-type]

    port = FakeShelterPort(
        shelters=shelters,
        user_to_shelter=user_to_shelter,
        verified_ids=verified_ids,
    )
    weather_service = ShelterWeatherService(
        weather_client=OpenMeteoWeatherClient(settings=settings),
        cache=BoundedWeatherCache(),
        settings=settings,
    )
    return ShelterWeatherContextService(
        weather_service=weather_service,
        shelter_port=port,
        repository=repo,
    )


def _shelter_user(user_id: str = "u-1") -> CurrentUser:
    return CurrentUser(
        user_id=user_id,
        email=f"{user_id}@shelter.example",
        role="shelter",
        is_verified=True,
    )


def _donor_user() -> CurrentUser:
    return CurrentUser(
        user_id="donor-1",
        email="donor@example",
        role="donor",
        is_verified=False,
    )


def _admin_user() -> CurrentUser:
    return CurrentUser(
        user_id="admin-1",
        email="admin@example",
        role="admin",
        is_verified=True,
    )


@pytest.mark.shelters
def test_unauthenticated_requests_return_401():
    app = _create_test_app()
    with TestClient(app) as client:
        for path in [
            "/api/v1/weather/me/current",
            "/api/v1/weather/me/forecast",
            "/api/v1/weather/me/history",
            "/api/v1/weather/sh-1/latest",
            "/api/v1/weather/sh-1/history",
        ]:
            resp = client.get(path)
            assert resp.status_code == 401
            assert resp.json()["error_code"] == "UNAUTHORIZED"


@pytest.mark.shelters
def test_incorrect_role_returns_403():
    app = _create_test_app()
    app.dependency_overrides[get_current_user] = _donor_user
    app.dependency_overrides[get_weather_context_service] = lambda: _build_context_service(
        shelters={},
        user_to_shelter={},
    )
    with TestClient(app) as client:
        for path in [
            "/api/v1/weather/me/current",
            "/api/v1/weather/me/forecast",
            "/api/v1/weather/me/history",
            "/api/v1/weather/sh-1/latest",
            "/api/v1/weather/sh-1/history",
        ]:
            resp = client.get(path)
            assert resp.status_code == 403
            assert resp.json()["error_code"] == "FORBIDDEN"


@pytest.mark.shelters
def test_shelter_user_gets_own_current_forecast_and_history():
    app = _create_test_app()
    ctx_service = _build_context_service(
        shelters={
            "sh-1": {
                "shelter_name": "Northside Shelter",
                "city": "Delhi",
                "latitude": 28.6139,
                "longitude": 77.2090,
            }
        },
        user_to_shelter={"u-1": "sh-1"},
        verified_ids={"sh-1"},
    )
    app.dependency_overrides[get_current_user] = lambda: _shelter_user("u-1")
    app.dependency_overrides[get_weather_context_service] = lambda: ctx_service

    with respx.mock(assert_all_called=True) as mock:
        mock.get(FORECAST_URL).mock(
            side_effect=[
                httpx.Response(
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
                ),
                httpx.Response(
                    200,
                    json={
                        "daily": {
                            "time": ["2026-12-20", "2026-12-21"],
                            "weather_code": [3, 71],
                            "temperature_2m_max": [12.0, 10.0],
                            "temperature_2m_min": [4.0, 3.0],
                            "wind_speed_10m_max": [14.0, 15.0],
                            "relative_humidity_2m_mean": [68, 72],
                        }
                    },
                ),
            ]
        )
        mock.get(ARCHIVE_URL).mock(
            return_value=httpx.Response(
                200,
                json={
                    "daily": {
                        "time": ["2026-12-10", "2026-12-11"],
                        "weather_code": [2, 3],
                        "temperature_2m_max": [13.0, 11.0],
                        "temperature_2m_min": [5.0, 4.0],
                        "temperature_2m_mean": [9.0, 7.5],
                        "wind_speed_10m_max": [10.0, 12.0],
                        "relative_humidity_2m_mean": [65, 70],
                    }
                },
            )
        )

        with TestClient(app) as client:
            cur = client.get("/api/v1/weather/me/current")
            assert cur.status_code == 200
            cur_data = cur.json()["data"]
            assert cur_data["context"]["shelter_id"] == "sh-1"
            assert cur_data["weather"]["current"]["temperature_c"] == 6.0
            assert cur_data["weather"]["metadata"]["source"] == "open_meteo"

            fc = client.get("/api/v1/weather/me/forecast?days=2")
            assert fc.status_code == 200
            fc_data = fc.json()["data"]
            assert fc_data["forecast"]["forecast_days"] == 2
            assert len(fc_data["forecast"]["days"]) == 2

            hist = client.get(
                "/api/v1/weather/me/history?start_date=2026-12-10&end_date=2026-12-11"
            )
            assert hist.status_code == 200
            hist_data = hist.json()["data"]
            assert hist_data["history"]["start_date"] == "2026-12-10"
            assert len(hist_data["history"]["days"]) == 2


@pytest.mark.shelters
def test_missing_shelter_profile_returns_404():
    app = _create_test_app()
    app.dependency_overrides[get_current_user] = lambda: _shelter_user("u-missing")
    app.dependency_overrides[get_weather_context_service] = lambda: _build_context_service(
        shelters={},
        user_to_shelter={},
    )
    with TestClient(app) as client:
        resp = client.get("/api/v1/weather/me/current")
        assert resp.status_code == 404
        assert resp.json()["error_code"] == "NOT_FOUND"


@pytest.mark.shelters
def test_invalid_historical_date_range_returns_422():
    app = _create_test_app()
    app.dependency_overrides[get_current_user] = lambda: _shelter_user("u-1")
    app.dependency_overrides[get_weather_context_service] = lambda: _build_context_service(
        shelters={"sh-1": {"city": "Delhi", "latitude": 28.6139, "longitude": 77.2090}},
        user_to_shelter={"u-1": "sh-1"},
    )
    with TestClient(app) as client:
        resp_me = client.get(
            "/api/v1/weather/me/history?start_date=2026-12-20&end_date=2026-12-10"
        )
        assert resp_me.status_code == 422

        resp_scoped = client.get(
            "/api/v1/weather/sh-1/history?start_date=2026-12-20&end_date=2026-12-10"
        )
        assert resp_scoped.status_code == 422


@pytest.mark.shelters
def test_cross_shelter_access_denied_and_admin_allowed():
    seeded = [
        build_weather_record_document(
            shelter_id="sh-2",
            city="Shimla",
            temperature_c=2.0,
            feels_like_c=-1.0,
            min_forecast_temp_c=0.0,
            humidity_pct=74.0,
            wind_kph=16.0,
            source="open_meteo",
            fetched_at=datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc),
            is_stale=False,
        )
    ]
    ctx_service = _build_context_service(
        shelters={
            "sh-1": {"city": "Delhi", "latitude": 28.6139, "longitude": 77.2090},
            "sh-2": {"city": "Shimla", "latitude": 31.1048, "longitude": 77.1734},
        },
        user_to_shelter={"u-1": "sh-1", "u-2": "sh-2"},
        seed_records=[dict(r) for r in seeded],
    )
    app = _create_test_app()
    app.dependency_overrides[get_weather_context_service] = lambda: ctx_service

    # Shelter user 1 cannot read Shelter 2
    app.dependency_overrides[get_current_user] = lambda: _shelter_user("u-1")
    with TestClient(app) as client:
        denied_latest = client.get("/api/v1/weather/sh-2/latest")
        assert denied_latest.status_code == 403
        denied_hist = client.get("/api/v1/weather/sh-2/history")
        assert denied_hist.status_code == 403

    # Admin can read Shelter 2 stored history and latest weather
    app.dependency_overrides[get_current_user] = _admin_user
    with respx.mock(assert_all_called=True) as mock:
        mock.get(FORECAST_URL).mock(
            return_value=httpx.Response(
                200,
                json={"current": {"temperature_2m": 2.0, "weather_code": 71}},
            )
        )
        with TestClient(app) as client:
            ok_latest = client.get("/api/v1/weather/sh-2/latest")
            assert ok_latest.status_code == 200
            assert ok_latest.json()["data"]["context"]["shelter_id"] == "sh-2"

            ok_hist = client.get("/api/v1/weather/sh-2/history?limit=10")
            assert ok_hist.status_code == 200
            assert len(ok_hist.json()["data"]["records"]) == 1
            assert ok_hist.json()["data"]["records"][0]["shelter_id"] == "sh-2"


@pytest.mark.shelters
def test_upstream_weather_failure_returns_503_when_fallback_disabled():
    app = _create_test_app()
    app.dependency_overrides[get_current_user] = lambda: _shelter_user("u-1")
    app.dependency_overrides[get_weather_context_service] = lambda: _build_context_service(
        shelters={"sh-1": {"city": "Delhi", "latitude": 28.6139, "longitude": 77.2090}},
        user_to_shelter={"u-1": "sh-1"},
        fallback_to_mock=False,
    )

    with respx.mock(assert_all_called=True) as mock:
        mock.get(FORECAST_URL).mock(side_effect=httpx.ReadTimeout("timeout"))
        with TestClient(app) as client:
            resp = client.get("/api/v1/weather/me/current")
            assert resp.status_code == 503
            assert resp.json()["error_code"] == "WEATHER_TIMEOUT"
