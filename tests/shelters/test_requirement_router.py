"""
Member 3 – Route-level tests for Shelter Requirements & Priority Feed FastAPI endpoints.

Uses `FastAPI.dependency_overrides` with fake `CurrentUser`, fake `ShelterVerificationPort`,
fake `ReservationCheckPort`, and in-memory `ShelterRepository`.
No live MongoDB instance or real JWT credentials are required.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.middleware.auth_middleware import get_current_user
from app.middleware.error_handler import register_exception_handlers
from app.modules.shelters.models import build_weather_record_document
from app.modules.shelters.repository import ShelterRepository
from app.modules.shelters.router import get_requirement_service, router as shelters_router
from app.modules.shelters.service import ShelterRequirementService
from app.shared.exceptions import UnauthorizedError
from app.shared.schemas import CurrentUser
from tests.shelters.test_requirement_service import (
    FakeReservationPort,
    FakeShelterPort,
    GuardedFakeDatabase,
)

pytestmark = pytest.mark.shelters


def _create_test_app() -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(shelters_router, prefix="/api/v1")
    return app


def _make_user(user_id: str, role: str = "shelter") -> CurrentUser:
    return CurrentUser(
        user_id=user_id,
        email=f"{user_id}@example.org",
        role=role,  # type: ignore[arg-type]
        is_verified=True,
    )


def _build_service(
    *,
    verified: dict[str, bool] | None = None,
    reservation_port: FakeReservationPort | None = None,
    seed_weather: bool = True,
) -> tuple[ShelterRequirementService, ShelterRepository]:
    db = GuardedFakeDatabase()
    repo = ShelterRepository(db)  # type: ignore[arg-type]
    if seed_weather:
        repo.save_weather_record(
            build_weather_record_document(
                shelter_id="s-1",
                city="Delhi",
                temperature_c=4.0,
                feels_like_c=1.0,
                min_forecast_temp_c=3.0,
                humidity_pct=70.0,
                wind_kph=14.0,
                source="open_meteo",
                fetched_at=datetime(2026, 12, 20, 8, 30, tzinfo=timezone.utc),
            )
        )
    shelter_port = FakeShelterPort(
        user_to_shelter={"u-1": "s-1", "u-2": "s-2"},
        verified=verified if verified is not None else {"s-1": True, "s-2": True},
    )
    service = ShelterRequirementService(
        repository=repo,
        shelter_port=shelter_port,
        reservation_port=reservation_port,
    )
    return service, repo


def _unauth_dependency() -> CurrentUser:
    raise UnauthorizedError("Authentication required")


def test_shelters_status_and_route_order_preserved() -> None:
    app = _create_test_app()
    client = TestClient(app)

    resp = client.get("/api/v1/shelters/status")
    assert resp.status_code == 200
    assert resp.json()["module"] == "shelters"

    paths = {route.path for route in app.routes if hasattr(route, "path")}
    assert "/api/v1/weather/me/current" in paths
    assert "/api/v1/weather/me/forecast" in paths
    assert "/api/v1/weather/me/history" in paths
    assert "/api/v1/weather/{shelter_id}/latest" in paths
    assert "/api/v1/weather/{shelter_id}/history" in paths
    assert "/api/v1/shelters/priority" in paths
    assert "/api/v1/requirements" in paths
    assert "/api/v1/requirements/{requirement_id}" in paths


def test_unauthenticated_requests_return_401() -> None:
    app = _create_test_app()
    app.dependency_overrides[get_current_user] = _unauth_dependency
    client = TestClient(app)

    assert client.post("/api/v1/requirements", json={"category": "blanket", "quantity_needed": 10}).status_code == 401
    assert client.get("/api/v1/requirements").status_code == 401
    assert client.get("/api/v1/requirements/req-1").status_code == 401
    assert client.patch("/api/v1/requirements/req-1", json={"notes": "x"}).status_code == 401
    assert client.delete("/api/v1/requirements/req-1").status_code == 401
    assert client.get("/api/v1/shelters/priority").status_code == 401


def test_unconfigured_requirement_service_fails_closed_with_503() -> None:
    app = _create_test_app()
    app.dependency_overrides[get_current_user] = lambda: _make_user("u-1", "shelter")
    client = TestClient(app)

    resp = client.post("/api/v1/requirements", json={"category": "blanket", "quantity_needed": 20})
    assert resp.status_code == 503
    body = resp.json()
    assert body["success"] is False
    assert body["error_code"] == "REQUIREMENT_SERVICE_NOT_CONFIGURED"

    priority_resp = client.get("/api/v1/shelters/priority")
    assert priority_resp.status_code == 503


def test_role_restrictions_block_donors_from_private_requirements() -> None:
    app = _create_test_app()
    service, _ = _build_service(reservation_port=FakeReservationPort())
    app.dependency_overrides[get_current_user] = lambda: _make_user("u-donor", "donor")
    app.dependency_overrides[get_requirement_service] = lambda: service
    client = TestClient(app)

    assert client.post("/api/v1/requirements", json={"category": "blanket", "quantity_needed": 10}).status_code == 403
    assert client.get("/api/v1/requirements").status_code == 403
    assert client.get("/api/v1/requirements/doc-1").status_code == 403
    assert client.patch("/api/v1/requirements/doc-1", json={"notes": "x"}).status_code == 403
    assert client.delete("/api/v1/requirements/doc-1").status_code == 403

    # Donors CAN access the public-to-authenticated priority feed
    priority = client.get("/api/v1/shelters/priority")
    assert priority.status_code == 200
    assert priority.json()["success"] is True


def test_full_requirement_crud_lifecycle_and_api_envelope() -> None:
    app = _create_test_app()
    service, _ = _build_service(reservation_port=FakeReservationPort(active_ids=set()))
    app.dependency_overrides[get_current_user] = lambda: _make_user("u-1", "shelter")
    app.dependency_overrides[get_requirement_service] = lambda: service
    client = TestClient(app)

    # POST /requirements -> 201
    create_resp = client.post(
        "/api/v1/requirements",
        json={"category": "blanket", "quantity_needed": 80, "notes": "Overnight surge"},
    )
    assert create_resp.status_code == 201
    create_body = create_resp.json()
    assert create_body["success"] is True
    assert "request_id" in create_body
    req_data = create_body["data"]
    req_id = req_data["id"]
    assert req_data["shelter_id"] == "s-1"
    assert req_data["quantity_remaining"] == 80
    assert req_data["urgency_level"] == "critical"

    # GET /requirements -> 200 with filters
    list_resp = client.get("/api/v1/requirements?category=blanket&status=open&limit=10")
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert list_body["success"] is True
    assert len(list_body["data"]) == 1

    # GET /requirements/{id} -> 200
    get_resp = client.get(f"/api/v1/requirements/{req_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["id"] == req_id

    # PATCH /requirements/{id} -> 200
    patch_resp = client.patch(
        f"/api/v1/requirements/{req_id}",
        json={"quantity_fulfilled": 30, "notes": "Partial shipment received"},
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()["data"]
    assert patched["status"] == "partially_fulfilled"
    assert patched["quantity_remaining"] == 50

    # GET /shelters/priority -> 200
    priority_resp = client.get("/api/v1/shelters/priority?cold_night_only=true&city=Delhi&limit=10")
    assert priority_resp.status_code == 200
    p_data = priority_resp.json()["data"]
    assert p_data["total"] == 1
    assert p_data["items"][0]["shelter_id"] == "s-1"
    assert p_data["items"][0]["total_quantity_remaining"] == 50

    # DELETE /requirements/{id} -> 200 (soft-close)
    del_resp = client.delete(f"/api/v1/requirements/{req_id}")
    assert del_resp.status_code == 200
    closed = del_resp.json()["data"]
    assert closed["status"] == "closed"
    assert closed["urgency_score"] == 0.0


def test_cross_shelter_and_admin_access_plus_conflict_and_validation_errors() -> None:
    app = _create_test_app()
    service, _ = _build_service(reservation_port=FakeReservationPort(active_ids={"doc-1"}))
    current: dict[str, CurrentUser] = {"user": _make_user("u-1", "shelter")}
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    app.dependency_overrides[get_requirement_service] = lambda: service
    client = TestClient(app)

    created = client.post("/api/v1/requirements", json={"category": "jacket", "quantity_needed": 40})
    assert created.status_code == 201
    req_id = created.json()["data"]["id"]

    # Validation error (422) on invalid payload / query
    assert client.post("/api/v1/requirements", json={"category": "jacket", "quantity_needed": 0}).status_code == 422
    assert client.get("/api/v1/shelters/priority?limit=999").status_code == 422
    assert client.patch(f"/api/v1/requirements/{req_id}", json={"quantity_fulfilled": 50}).status_code == 422

    # Active reservation blocks DELETE with 409
    conflict = client.delete(f"/api/v1/requirements/{req_id}")
    assert conflict.status_code == 409
    assert conflict.json()["error_code"] == "CONFLICT"

    # Cross-shelter access returns 403
    current["user"] = _make_user("u-2", "shelter")
    assert client.get(f"/api/v1/requirements/{req_id}").status_code == 403
    assert client.get("/api/v1/requirements?shelter_id=s-1").status_code == 403

    # Admin can inspect across shelters
    current["user"] = _make_user("u-admin", "admin")
    admin_get = client.get(f"/api/v1/requirements/{req_id}")
    assert admin_get.status_code == 200
    admin_list = client.get("/api/v1/requirements?shelter_id=s-1")
    assert admin_list.status_code == 200
    assert len(admin_list.json()["data"]) == 1

    # Missing requirement returns 404
    assert client.get("/api/v1/requirements/nonexistent").status_code == 404


def test_unverified_shelter_and_missing_reservation_port_responses() -> None:
    app = _create_test_app()
    unverified_service, _ = _build_service(verified={"s-1": False}, reservation_port=None)
    app.dependency_overrides[get_current_user] = lambda: _make_user("u-1", "shelter")
    app.dependency_overrides[get_requirement_service] = lambda: unverified_service
    client = TestClient(app)

    resp = client.post("/api/v1/requirements", json={"category": "blanket", "quantity_needed": 10})
    assert resp.status_code == 403
    assert resp.json()["error_code"] == "FORBIDDEN"

    no_res_service, _ = _build_service(verified={"s-1": True}, reservation_port=None)
    app.dependency_overrides[get_requirement_service] = lambda: no_res_service
    created = client.post("/api/v1/requirements", json={"category": "blanket", "quantity_needed": 10})
    assert created.status_code == 201
    req_id = created.json()["data"]["id"]

    del_resp = client.delete(f"/api/v1/requirements/{req_id}")
    assert del_resp.status_code == 503
    assert del_resp.json()["error_code"] == "RESERVATION_PORT_NOT_CONFIGURED"
