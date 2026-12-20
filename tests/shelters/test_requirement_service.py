"""
Member 3 – Unit tests for `ShelterRequirementService` and `RequirementPort` methods.

Uses fake repositories, fake verification/ownership ports, and fake reservation ports;
no MongoDB instance, HTTP calls, or real JWT authentication required.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
import pytest

from app.database import collections as col
from app.modules.shelters.models import build_weather_record_document
from app.modules.shelters.repository import ShelterRepository, ShelterRepositoryError
from app.modules.shelters.schemas import (
    RequirementCreateRequest,
    RequirementListQuery,
    RequirementUpdateRequest,
)
from app.modules.shelters.service import ShelterRequirementService
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel
from app.shared.exceptions import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationDomainError,
)
from app.shared.schemas import CurrentUser

pytestmark = pytest.mark.shelters

ALLOWED_COLLECTIONS = {col.SHELTER_REQUIREMENTS, col.WEATHER_RECORDS}


def _matches_query(doc: dict[str, Any], query: dict[str, Any]) -> bool:
    for key, expected in query.items():
        actual = doc.get(key)
        if isinstance(expected, dict):
            if "$in" in expected and actual not in expected["$in"]:
                return False
            if "$gte" in expected and (actual is None or actual < expected["$gte"]):
                return False
            if "$lte" in expected and (actual is None or actual > expected["$lte"]):
                return False
        elif actual != expected:
            return False
    return True


class FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = list(docs)

    def sort(self, spec: str | list[tuple[str, int]], direction: int = 1) -> FakeCursor:
        if isinstance(spec, str):
            self._docs.sort(key=lambda d: d.get(spec), reverse=direction < 0)
        else:
            for field, dir_val in reversed(spec):
                self._docs.sort(key=lambda d: d.get(field), reverse=dir_val < 0)
        return self

    def limit(self, count: int) -> FakeCursor:
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class FakeCollection:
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
            doc["_id"] = f"doc-{self._next_id}"
            self._next_id += 1
        self.docs.append(doc)
        return SimpleNamespace(inserted_id=doc["_id"])

    def find(self, query: dict[str, Any]) -> FakeCursor:
        self._maybe_fail()
        return FakeCursor([dict(d) for d in self.docs if _matches_query(d, query)])

    def find_one(
        self,
        query: dict[str, Any],
        sort: list[tuple[str, int]] | None = None,
    ) -> dict[str, Any] | None:
        self._maybe_fail()
        matches = [dict(d) for d in self.docs if _matches_query(d, query)]
        if sort:
            for field, direction in reversed(sort):
                matches.sort(key=lambda d: d.get(field), reverse=direction < 0)
        return matches[0] if matches else None

    def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        *,
        return_document: Any = ReturnDocument.AFTER,
    ) -> dict[str, Any] | None:
        self._maybe_fail()
        for doc in self.docs:
            if _matches_query(doc, query):
                before = dict(doc)
                if "$set" in update:
                    doc.update(update["$set"])
                return before if return_document == ReturnDocument.BEFORE else dict(doc)
        return None


class GuardedFakeDatabase:
    def __init__(self, *, fail_with: Exception | None = None) -> None:
        self.accessed: list[str] = []
        self._collections: dict[str, FakeCollection] = {
            col.SHELTER_REQUIREMENTS: FakeCollection(fail_with=fail_with),
            col.WEATHER_RECORDS: FakeCollection(fail_with=fail_with),
        }

    def __getitem__(self, name: str) -> FakeCollection:
        self.accessed.append(name)
        if name not in ALLOWED_COLLECTIONS:
            raise AssertionError(f"Unauthorized cross-module collection access: {name}")
        return self._collections[name]


class FakeShelterPort:
    def __init__(
        self,
        *,
        user_to_shelter: dict[str, str],
        verified: dict[str, bool],
    ) -> None:
        self._user_to_shelter = user_to_shelter
        self._verified = verified

    def is_shelter_verified(self, shelter_id: str) -> bool:
        return self._verified.get(shelter_id, False)

    def get_shelter_location(self, shelter_id: str) -> dict[str, Any] | None:
        return {"city": "Delhi", "latitude": 28.6, "longitude": 77.2}

    def get_shelter_by_user_id(self, user_id: str) -> str | None:
        return self._user_to_shelter.get(user_id)


class FakeReservationPort:
    def __init__(
        self,
        *,
        active_ids: set[str] | None = None,
        fail_with: Exception | None = None,
    ) -> None:
        self._active_ids = active_ids or set()
        self._fail_with = fail_with

    def has_active_reservation(self, requirement_id: str) -> bool:
        if self._fail_with is not None:
            raise self._fail_with
        return requirement_id in self._active_ids


def _make_user(user_id: str, role: str = "shelter") -> CurrentUser:
    return CurrentUser(
        user_id=user_id,
        email=f"{user_id}@example.org",
        role=role,  # type: ignore[arg-type]
        is_verified=True,
    )


def _setup(
    *,
    verified: dict[str, bool] | None = None,
    reservation_port: FakeReservationPort | None = None,
    db_fail_with: Exception | None = None,
) -> tuple[ShelterRequirementService, ShelterRepository, GuardedFakeDatabase]:
    db = GuardedFakeDatabase(fail_with=db_fail_with)
    repo = ShelterRepository(db)  # type: ignore[arg-type]
    port = FakeShelterPort(
        user_to_shelter={"u-1": "s-1", "u-2": "s-2"},
        verified=verified if verified is not None else {"s-1": True, "s-2": True},
    )
    service = ShelterRequirementService(
        repository=repo,
        shelter_port=port,
        reservation_port=reservation_port,
    )
    return service, repo, db


def test_verified_shelter_creates_requirement_with_weather_urgency() -> None:
    service, repo, db = _setup()
    repo.save_weather_record(
        build_weather_record_document(
            shelter_id="s-1",
            city="Delhi",
            temperature_c=4.0,
            feels_like_c=1.0,
            min_forecast_temp_c=0.0,
            humidity_pct=72.0,
            wind_kph=18.0,
            source="open_meteo",
            fetched_at=datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc),
            is_stale=False,
        )
    )

    created = asyncio.run(
        service.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(
                category=ItemCategory.BLANKET,
                quantity_needed=100,
                notes="Cold-night emergency blankets",
            ),
        )
    )

    assert created.shelter_id == "s-1"
    assert created.quantity_remaining == 100
    assert created.is_cold_night_triggered is True  # 0.0°C preserved as valid critical reading
    assert created.urgency_level == UrgencyLevel.CRITICAL
    assert created.urgency_score >= 75.0
    assert set(db.accessed) == ALLOWED_COLLECTIONS


def test_unverified_shelter_receives_403_on_create() -> None:
    service, _, _ = _setup(verified={"s-1": False})

    with pytest.raises(ForbiddenError) as exc_info:
        asyncio.run(
            service.create_requirement(
                _make_user("u-1"),
                RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=20),
            )
        )
    assert exc_info.value.status_code == 403


def test_ownership_enforcement_and_admin_access() -> None:
    service, _, _ = _setup()
    req_s1 = asyncio.run(
        service.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=40),
        )
    )

    # Shelter 2 cannot read, list, update, or close Shelter 1's requirement
    with pytest.raises(ForbiddenError):
        asyncio.run(service.get_requirement(_make_user("u-2"), req_s1.id))
    with pytest.raises(ForbiddenError):
        asyncio.run(
            service.list_requirements(
                _make_user("u-2"),
                RequirementListQuery(shelter_id="s-1"),
            )
        )
    with pytest.raises(ForbiddenError):
        asyncio.run(
            service.update_requirement(
                _make_user("u-2"),
                req_s1.id,
                RequirementUpdateRequest(notes="Unauthorized"),
            )
        )

    # Donor cannot list requirements
    with pytest.raises(ForbiddenError):
        asyncio.run(service.list_requirements(_make_user("u-donor", role="donor")))

    # Admin can retrieve and list across shelters
    admin_get = asyncio.run(service.get_requirement(_make_user("u-admin", role="admin"), req_s1.id))
    assert admin_get.id == req_s1.id
    admin_list = asyncio.run(service.list_requirements(_make_user("u-admin", role="admin")))
    assert len(admin_list) == 1

    with pytest.raises(NotFoundError):
        asyncio.run(service.get_requirement(_make_user("u-1"), "does-not-exist"))


def test_update_lifecycle_validation_and_fulfilled_clears_urgency() -> None:
    service, repo, _ = _setup()
    repo.save_weather_record(
        build_weather_record_document(
            shelter_id="s-1",
            city="Delhi",
            temperature_c=5.0,
            feels_like_c=2.0,
            min_forecast_temp_c=3.0,
            humidity_pct=68.0,
            wind_kph=15.0,
            source="open_meteo",
            fetched_at=datetime(2026, 12, 20, 8, 30, tzinfo=timezone.utc),
            is_stale=False,
        )
    )
    created = asyncio.run(
        service.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=50),
        )
    )
    assert created.urgency_level == UrgencyLevel.CRITICAL

    # Invalid fulfilled > needed rejected
    with pytest.raises(ValidationDomainError):
        asyncio.run(
            service.update_requirement(
                _make_user("u-1"),
                created.id,
                RequirementUpdateRequest(quantity_fulfilled=60),
            )
        )

    # Cannot bypass reservation check by setting status='closed' via update
    with pytest.raises(ValidationDomainError):
        asyncio.run(
            service.update_requirement(
                _make_user("u-1"),
                created.id,
                RequirementUpdateRequest(status=RequirementStatus.CLOSED),
            )
        )

    # Partial fulfillment transitions status and lowers score
    partial = asyncio.run(
        service.update_requirement(
            _make_user("u-1"),
            created.id,
            RequirementUpdateRequest(quantity_fulfilled=25),
        )
    )
    assert partial.status == RequirementStatus.PARTIALLY_FULFILLED
    assert partial.quantity_remaining == 25
    assert partial.urgency_score < created.urgency_score

    # Full fulfillment sets score=0.0 and LOW urgency
    fulfilled = asyncio.run(
        service.update_requirement(
            _make_user("u-1"),
            created.id,
            RequirementUpdateRequest(quantity_fulfilled=50),
        )
    )
    assert fulfilled.status == RequirementStatus.FULFILLED
    assert fulfilled.urgency_score == 0.0
    assert fulfilled.urgency_level == UrgencyLevel.LOW


def test_close_requirement_reservation_safety_fail_closed() -> None:
    # 1. Missing reservation port -> fail closed 503
    service_no_port, _, _ = _setup(reservation_port=None)
    created = asyncio.run(
        service_no_port.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.JACKET, quantity_needed=30),
        )
    )
    with pytest.raises(AppError) as missing_exc:
        asyncio.run(service_no_port.close_requirement(_make_user("u-1"), created.id))
    assert missing_exc.value.status_code == 503

    # 2. Reservation check failure -> sanitized 503
    service_err, _, _ = _setup(
        reservation_port=FakeReservationPort(fail_with=RuntimeError("db password leak"))
    )
    req_err = asyncio.run(
        service_err.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.JACKET, quantity_needed=30),
        )
    )
    with pytest.raises(AppError) as port_exc:
        asyncio.run(service_err.close_requirement(_make_user("u-1"), req_err.id))
    assert port_exc.value.status_code == 503
    assert "password" not in port_exc.value.message

    # 3. Active reservation -> 409 Conflict
    service_active, _, _ = _setup(reservation_port=FakeReservationPort(active_ids={"doc-1"}))
    req_active = asyncio.run(
        service_active.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.JACKET, quantity_needed=30),
        )
    )
    with pytest.raises(ConflictError) as conflict_exc:
        asyncio.run(service_active.close_requirement(_make_user("u-1"), req_active.id))
    assert conflict_exc.value.status_code == 409

    # 4. No active reservation -> soft-closed cleanly
    service_ok, _, _ = _setup(reservation_port=FakeReservationPort(active_ids=set()))
    req_ok = asyncio.run(
        service_ok.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.JACKET, quantity_needed=30),
        )
    )
    closed = asyncio.run(service_ok.close_requirement(_make_user("u-1"), req_ok.id))
    assert closed.status == RequirementStatus.CLOSED
    assert closed.urgency_score == 0.0

    with pytest.raises(ConflictError):
        asyncio.run(service_ok.close_requirement(_make_user("u-1"), req_ok.id))


def test_missing_weather_does_not_become_zero_and_retains_previous_urgency() -> None:
    service, repo, _ = _setup()

    # No weather record -> missing does NOT become 0°C
    req = asyncio.run(
        service.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=40),
        )
    )
    assert req.is_cold_night_triggered is False
    assert req.urgency_level == UrgencyLevel.LOW
    assert req.urgency_score == 24.0

    # Seed previously calculated critical urgency, then recalculate with no weather record
    repo.update_requirement_weather_urgency(
        req.id,
        urgency_level=UrgencyLevel.CRITICAL,
        urgency_score=84.0,
        is_cold_night_triggered=True,
        is_weather_stale=False,
        weather_updated_at=datetime(2026, 12, 20, 7, 0, tzinfo=timezone.utc),
        latest_weather_record_id="wr-old",
    )
    recalculated = asyncio.run(service.recalculate_requirement_urgency(req.id))
    assert recalculated.urgency_score == 84.0
    assert recalculated.urgency_level == UrgencyLevel.CRITICAL
    assert recalculated.is_cold_night_triggered is True
    assert recalculated.is_weather_stale is True


def test_priority_feed_aggregation_and_city_filter_honesty() -> None:
    service, repo, db = _setup()
    asyncio.run(
        service.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=100),
        )
    )
    asyncio.run(
        service.create_requirement(
            _make_user("u-2"),
            RequirementCreateRequest(category=ItemCategory.JACKET, quantity_needed=50),
        )
    )

    # Without city metadata in weather_records, city filtering must fail honestly
    with pytest.raises(ValidationDomainError) as city_exc:
        asyncio.run(service.get_priority_feed(city="Delhi"))
    assert "unavailable" in city_exc.value.message.lower()

    # Add weather records with city and cold-night difference
    now = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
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
            fetched_at=now,
        )
    )
    repo.save_weather_record(
        build_weather_record_document(
            shelter_id="s-2",
            city="Jaipur",
            temperature_c=18.0,
            feels_like_c=18.0,
            min_forecast_temp_c=16.0,
            humidity_pct=40.0,
            wind_kph=5.0,
            source="open_meteo",
            fetched_at=now,
        )
    )
    for req in repo.list_requirements():
        asyncio.run(service.recalculate_requirement_urgency(req["id"]))

    feed = asyncio.run(service.get_priority_feed(cold_night_only=True, limit=10))
    assert feed.total == 1
    assert feed.items[0].shelter_id == "s-1"
    assert feed.items[0].is_cold_night_triggered is True

    city_feed = asyncio.run(service.get_priority_feed(city="jaipur"))
    assert city_feed.total == 1
    assert city_feed.items[0].shelter_id == "s-2"
    assert set(db.accessed) == ALLOWED_COLLECTIONS


def test_requirement_port_methods_and_repository_error_sanitization() -> None:
    service, _, _ = _setup()
    req = asyncio.run(
        service.create_requirement(
            _make_user("u-1"),
            RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=40),
        )
    )
    summary = service.get_urgency_summary("s-1")
    assert summary["shelter_id"] == "s-1"
    assert "urgency_score" in summary

    service.record_fulfillment(req.id, 15)
    after_partial = asyncio.run(service.get_requirement(_make_user("u-1"), req.id))
    assert after_partial.quantity_fulfilled == 15
    assert after_partial.status == RequirementStatus.PARTIALLY_FULFILLED

    with pytest.raises(ValidationDomainError):
        service.record_fulfillment(req.id, 50)

    # Repository failure sanitization
    failing_service, _, _ = _setup(db_fail_with=PyMongoError("secret mongo uri"))
    with pytest.raises(ShelterRepositoryError) as exc_info:
        asyncio.run(
            failing_service.create_requirement(
                _make_user("u-1"),
                RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=10),
            )
        )
    assert "secret" not in exc_info.value.message
    assert exc_info.value.status_code == 503
