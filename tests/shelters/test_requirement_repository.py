"""
Member 3 – Tests for requirement/priority Pydantic schemas, document builder,
and `ShelterRepository` requirement & priority aggregation operations.

Uses in-memory fake MongoDB collections with strict collection ownership checks
so no running MongoDB instance or external module collection is ever touched.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

from pydantic import ValidationError
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
import pytest

from app.database import collections as col
from app.modules.shelters.models import (
    build_requirement_document,
    build_weather_record_document,
)
from app.modules.shelters.repository import ShelterRepository, ShelterRepositoryError
from app.modules.shelters.schemas import (
    PriorityFeedResponse,
    PriorityShelterItem,
    RequirementCreateRequest,
    RequirementListQuery,
    RequirementResponse,
    RequirementUpdateRequest,
    UrgencyEvaluationResponse,
)
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel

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
            doc["_id"] = f"req-{self._next_id}"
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
    """Fails immediately if repository touches any collection outside Member 3 ownership."""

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


# --- Schema Validation Tests ---


def test_requirement_create_request_validation() -> None:
    valid = RequirementCreateRequest(
        category=ItemCategory.BLANKET,
        quantity_needed=50,
        preferred_condition="new",
        notes="Urgent winter intake",
    )
    assert valid.category == ItemCategory.BLANKET
    assert valid.quantity_needed == 50

    with pytest.raises(ValidationError):
        RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=0)
    with pytest.raises(ValidationError):
        RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=-5)
    with pytest.raises(ValidationError):
        RequirementCreateRequest(category=ItemCategory.BLANKET, quantity_needed=True)  # type: ignore[arg-type]


def test_requirement_update_request_validation() -> None:
    valid = RequirementUpdateRequest(quantity_needed=80, quantity_fulfilled=30)
    assert valid.quantity_needed == 80
    assert valid.quantity_fulfilled == 30

    with pytest.raises(ValidationError):
        RequirementUpdateRequest(quantity_needed=20, quantity_fulfilled=25)
    with pytest.raises(ValidationError):
        RequirementUpdateRequest(quantity_fulfilled=-1)
    with pytest.raises(ValidationError):
        RequirementUpdateRequest(quantity_fulfilled=False)  # type: ignore[arg-type]


def test_requirement_list_query_and_response_schemas() -> None:
    query = RequirementListQuery(
        shelter_id="shelter-1",
        category=ItemCategory.JACKET,
        status=RequirementStatus.OPEN,
        urgency_level=UrgencyLevel.HIGH,
        limit=25,
    )
    assert query.limit == 25

    with pytest.raises(ValidationError):
        RequirementListQuery(limit=True)  # type: ignore[arg-type]

    now = datetime.now(timezone.utc)
    response = RequirementResponse(
        id="req-1",
        shelter_id="shelter-1",
        category=ItemCategory.BLANKET,
        quantity_needed=60,
        quantity_fulfilled=20,
        quantity_remaining=40,
        status=RequirementStatus.PARTIALLY_FULFILLED,
        urgency_level=UrgencyLevel.HIGH,
        urgency_score=64.5,
        is_cold_night_triggered=False,
        is_weather_stale=False,
        created_at=now,
        updated_at=now,
    )
    assert response.quantity_remaining == 40

    with pytest.raises(ValidationError):
        RequirementResponse(
            id="req-1",
            shelter_id="shelter-1",
            category=ItemCategory.BLANKET,
            quantity_needed=60,
            quantity_fulfilled=20,
            quantity_remaining=10,
            status=RequirementStatus.PARTIALLY_FULFILLED,
            urgency_level=UrgencyLevel.HIGH,
            urgency_score=64.5,
            created_at=now,
            updated_at=now,
        )

    with pytest.raises(ValidationError):
        RequirementResponse(
            id="req-1",
            shelter_id="shelter-1",
            category=ItemCategory.BLANKET,
            quantity_needed=60,
            quantity_fulfilled=20,
            quantity_remaining=40,
            status=RequirementStatus.PARTIALLY_FULFILLED,
            urgency_level=UrgencyLevel.HIGH,
            urgency_score=64.5,
            created_at=datetime(2026, 12, 20, 10, 0),  # naive timestamp rejected
            updated_at=now,
        )


def test_urgency_evaluation_and_priority_schemas() -> None:
    evaluation = UrgencyEvaluationResponse(
        urgency_score=78.0,
        urgency_level=UrgencyLevel.CRITICAL,
        is_cold_night_triggered=True,
        is_weather_stale=False,
        weather_available=True,
        retained_previous_urgency=False,
        unmet_need_ratio=1.0,
        weather_risk_score=54.0,
        wind_chill_adjustment=0.0,
        unmet_need_score=20.0,
        category_bonus=4.0,
        reason="Cold-Night trigger active.",
    )
    assert evaluation.urgency_level == UrgencyLevel.CRITICAL

    now = datetime.now(timezone.utc)
    feed = PriorityFeedResponse(
        items=[
            PriorityShelterItem(
                shelter_id="shelter-1",
                urgency_score=78.0,
                urgency_level=UrgencyLevel.CRITICAL,
                is_cold_night_triggered=True,
                is_weather_stale=False,
                active_requirements_count=2,
                total_quantity_needed=100,
                total_quantity_fulfilled=20,
                total_quantity_remaining=80,
                weather_updated_at=now,
                min_forecast_temp_c=3.0,
                city="Delhi",
            )
        ],
        total=1,
        cold_night_only=True,
        city_filter="Delhi",
        generated_at=now,
    )
    assert feed.total == 1


# --- Document Builder Tests ---


def test_build_requirement_document_defaults() -> None:
    doc = build_requirement_document(
        shelter_id="shelter-1",
        category=ItemCategory.BLANKET,
        quantity_needed=40,
    )
    assert doc["shelter_id"] == "shelter-1"
    assert doc["category"] == "blanket"
    assert doc["quantity_needed"] == 40
    assert doc["quantity_fulfilled"] == 0
    assert doc["status"] == "open"
    assert doc["urgency_level"] == "low"
    assert doc["urgency_score"] == 0.0
    assert doc["is_cold_night_triggered"] is False
    assert doc["is_weather_stale"] is False
    assert doc["preferred_condition"] is None
    assert doc["notes"] is None
    assert doc["created_at"].tzinfo == timezone.utc
    assert doc["updated_at"].tzinfo == timezone.utc


# --- Repository Operations & Ownership Tests ---


def test_create_get_update_and_soft_close_requirement() -> None:
    db = GuardedFakeDatabase()
    repo = ShelterRepository(db)  # type: ignore[arg-type]

    created = repo.create_requirement(
        build_requirement_document(
            shelter_id="shelter-a",
            category=ItemCategory.BLANKET,
            quantity_needed=100,
            notes="Initial request",
        )
    )
    req_id = created["id"]
    assert "_id" not in created
    assert created["status"] == "open"

    fetched = repo.get_requirement_by_id(req_id)
    assert fetched is not None
    assert fetched["quantity_needed"] == 100

    original_updated = created["updated_at"]
    updated = repo.update_requirement(
        req_id,
        {"_id": "should-be-ignored", "notes": "Updated note", "quantity_fulfilled": 25},
    )
    assert updated is not None
    assert updated["id"] == req_id
    assert updated["notes"] == "Updated note"
    assert updated["quantity_fulfilled"] == 25
    assert updated["updated_at"] >= original_updated

    closed = repo.soft_close_requirement(req_id)
    assert closed is not None
    assert closed["status"] == "closed"
    assert closed["urgency_score"] == 0.0
    assert closed["urgency_level"] == "low"

    # Document must still exist (soft-closed, never physically deleted)
    persisted = repo.get_requirement_by_id(req_id)
    assert persisted is not None
    assert persisted["status"] == "closed"
    assert set(db.accessed) == ALLOWED_COLLECTIONS


def test_update_and_close_missing_requirement_return_none() -> None:
    db = GuardedFakeDatabase()
    repo = ShelterRepository(db)  # type: ignore[arg-type]

    assert repo.update_requirement("missing-id", {"notes": "noop"}) is None
    assert repo.soft_close_requirement("missing-id") is None
    assert (
        repo.update_requirement_weather_urgency(
            "missing-id",
            urgency_level=UrgencyLevel.HIGH,
            urgency_score=65.0,
            is_cold_night_triggered=False,
            is_weather_stale=False,
            weather_updated_at=datetime.now(timezone.utc),
        )
        is None
    )


def test_list_requirements_filtering_and_deterministic_sorting() -> None:
    db = GuardedFakeDatabase()
    repo = ShelterRepository(db)  # type: ignore[arg-type]
    base_time = datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc)

    repo.create_requirement(
        build_requirement_document(
            shelter_id="s-1",
            category=ItemCategory.BLANKET,
            quantity_needed=50,
            urgency_level=UrgencyLevel.MODERATE,
            urgency_score=40.0,
            created_at=base_time,
        )
    )
    repo.create_requirement(
        build_requirement_document(
            shelter_id="s-1",
            category=ItemCategory.JACKET,
            quantity_needed=30,
            urgency_level=UrgencyLevel.CRITICAL,
            urgency_score=85.0,
            created_at=base_time + timedelta(minutes=10),
        )
    )
    repo.create_requirement(
        build_requirement_document(
            shelter_id="s-2",
            category=ItemCategory.BLANKET,
            quantity_needed=80,
            status=RequirementStatus.PARTIALLY_FULFILLED,
            urgency_level=UrgencyLevel.CRITICAL,
            urgency_score=85.0,
            created_at=base_time + timedelta(minutes=20),
        )
    )

    all_sorted = repo.list_requirements()
    assert [r["urgency_score"] for r in all_sorted] == [85.0, 85.0, 40.0]
    assert all_sorted[0]["shelter_id"] == "s-2"  # newer tie-break first

    s1_jackets = repo.list_requirements(
        shelter_id="s-1",
        category=ItemCategory.JACKET,
        status=RequirementStatus.OPEN,
        urgency_level=UrgencyLevel.CRITICAL,
    )
    assert len(s1_jackets) == 1
    assert s1_jackets[0]["category"] == "jacket"


def test_update_requirement_weather_urgency() -> None:
    db = GuardedFakeDatabase()
    repo = ShelterRepository(db)  # type: ignore[arg-type]

    created = repo.create_requirement(
        build_requirement_document(
            shelter_id="s-1",
            category=ItemCategory.BLANKET,
            quantity_needed=100,
        )
    )
    ts = datetime(2026, 12, 20, 9, 30, tzinfo=timezone.utc)
    updated = repo.update_requirement_weather_urgency(
        created["id"],
        urgency_level=UrgencyLevel.CRITICAL,
        urgency_score=82.0,
        is_cold_night_triggered=True,
        is_weather_stale=True,
        weather_updated_at=ts,
        latest_weather_record_id="wr-10",
    )
    assert updated is not None
    assert updated["urgency_level"] == "critical"
    assert updated["urgency_score"] == 82.0
    assert updated["is_cold_night_triggered"] is True
    assert updated["is_weather_stale"] is True
    assert updated["weather_updated_at"] == ts
    assert updated["latest_weather_record_id"] == "wr-10"


def test_aggregate_shelter_priorities_uses_only_member3_collections() -> None:
    db = GuardedFakeDatabase()
    repo = ShelterRepository(db)  # type: ignore[arg-type]
    now = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)

    repo.create_requirement(
        build_requirement_document(
            shelter_id="s-1",
            category=ItemCategory.BLANKET,
            quantity_needed=100,
            quantity_fulfilled=40,
            status=RequirementStatus.PARTIALLY_FULFILLED,
            urgency_level=UrgencyLevel.CRITICAL,
            urgency_score=80.0,
            is_cold_night_triggered=True,
        )
    )
    repo.create_requirement(
        build_requirement_document(
            shelter_id="s-1",
            category=ItemCategory.JACKET,
            quantity_needed=50,
            quantity_fulfilled=0,
            urgency_level=UrgencyLevel.HIGH,
            urgency_score=60.0,
        )
    )
    # Closed requirement must be excluded from active priority roll-up
    repo.create_requirement(
        build_requirement_document(
            shelter_id="s-1",
            category=ItemCategory.BLANKET,
            quantity_needed=200,
            status=RequirementStatus.CLOSED,
            urgency_level=UrgencyLevel.CRITICAL,
            urgency_score=99.0,
        )
    )
    repo.create_requirement(
        build_requirement_document(
            shelter_id="s-2",
            category=ItemCategory.JACKET,
            quantity_needed=40,
            urgency_level=UrgencyLevel.MODERATE,
            urgency_score=40.0,
            is_cold_night_triggered=False,
        )
    )

    repo.save_weather_record(
        build_weather_record_document(
            shelter_id="s-1",
            city="Delhi",
            temperature_c=5.0,
            feels_like_c=2.0,
            min_forecast_temp_c=3.0,
            humidity_pct=70.0,
            wind_kph=14.0,
            source="open_meteo",
            fetched_at=now,
            is_stale=True,
        )
    )
    repo.save_weather_record(
        build_weather_record_document(
            shelter_id="s-2",
            city="Jaipur",
            temperature_c=16.0,
            feels_like_c=15.0,
            min_forecast_temp_c=12.0,
            humidity_pct=45.0,
            wind_kph=8.0,
            source="open_meteo",
            fetched_at=now,
            is_stale=False,
        )
    )

    all_priorities = repo.aggregate_shelter_priorities()
    assert len(all_priorities) == 2
    assert all_priorities[0]["shelter_id"] == "s-1"
    assert all_priorities[0]["urgency_score"] == 80.0
    assert all_priorities[0]["active_requirements_count"] == 2
    assert all_priorities[0]["total_quantity_needed"] == 150
    assert all_priorities[0]["total_quantity_fulfilled"] == 40
    assert all_priorities[0]["total_quantity_remaining"] == 110
    assert all_priorities[0]["is_cold_night_triggered"] is True
    assert all_priorities[0]["is_weather_stale"] is True
    assert all_priorities[0]["city"] == "Delhi"
    assert all_priorities[0]["min_forecast_temp_c"] == 3.0

    cold_only = repo.aggregate_shelter_priorities(cold_night_only=True)
    assert [item["shelter_id"] for item in cold_only] == ["s-1"]

    city_filtered = repo.aggregate_shelter_priorities(city="jaipur")
    assert [item["shelter_id"] for item in city_filtered] == ["s-2"]
    assert set(db.accessed) == ALLOWED_COLLECTIONS


def test_pymongo_errors_are_sanitized_to_repository_error() -> None:
    db = GuardedFakeDatabase(fail_with=PyMongoError("internal mongo connection string leak"))
    repo = ShelterRepository(db)  # type: ignore[arg-type]

    with pytest.raises(ShelterRepositoryError) as create_exc:
        repo.create_requirement(
            build_requirement_document(
                shelter_id="s-1",
                category=ItemCategory.BLANKET,
                quantity_needed=10,
            )
        )
    assert "connection string" not in str(create_exc.value)
    assert create_exc.value.status_code == 503

    with pytest.raises(ShelterRepositoryError):
        repo.update_requirement("req-1", {"notes": "test"})
    with pytest.raises(ShelterRepositoryError):
        repo.list_requirements()
    with pytest.raises(ShelterRepositoryError):
        repo.aggregate_shelter_priorities()
