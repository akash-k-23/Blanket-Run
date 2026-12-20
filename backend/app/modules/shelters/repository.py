"""
Member 3 – Data access repository exclusively touching owned MongoDB collections:
- `shelter_requirements`
- `weather_records`

Hard Rule (ARCHITECTURE.md §3):
Never read from or write to Member 1's `shelters` collection or any other module's collection.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError


def _requirement_id_filter(requirement_id: str) -> dict[str, Any]:
    if isinstance(requirement_id, str) and ObjectId.is_valid(requirement_id):
        return {"$or": [{"_id": ObjectId(requirement_id)}, {"_id": requirement_id}]}
    return {"_id": requirement_id}

from app.database import collections as col
from app.modules.shelters.models import (
    ShelterRequirementDocument,
    WeatherRecordDocument,
    serialize_mongo_document,
    utc_now,
)
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel
from app.shared.exceptions import AppError
from app.shared.powertools import logger

_ACTIVE_REQUIREMENT_STATUSES = (
    RequirementStatus.OPEN.value,
    RequirementStatus.PARTIALLY_FULFILLED.value,
)


class ShelterRepositoryError(AppError):
    """Typed storage error returned when Member 3 MongoDB operations fail."""

    def __init__(self, message: str = "Shelter storage operation failed.") -> None:
        super().__init__(
            message=message,
            error_code="SHELTER_STORAGE_ERROR",
            status_code=503,
        )


class ShelterRepository:
    """PyMongo repository scoped strictly to `shelter_requirements` and `weather_records`."""

    def __init__(self, db: Database) -> None:
        self._db = db
        self._requirements = db[col.SHELTER_REQUIREMENTS]
        self._weather_records = db[col.WEATHER_RECORDS]

    def save_weather_record(self, document: WeatherRecordDocument) -> dict[str, Any]:
        """Persist a weather observation into `weather_records` and return serialized record."""
        payload = dict(document)
        try:
            result = self._weather_records.insert_one(payload)
        except PyMongoError as exc:
            logger.error(
                "Failed to persist weather record",
                extra={"collection": col.WEATHER_RECORDS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to save weather observation.") from exc

        payload["_id"] = result.inserted_id
        return serialize_mongo_document(payload)

    def get_latest_weather_record(self, shelter_id: str) -> dict[str, Any] | None:
        """Retrieve the most recent `weather_records` snapshot for a shelter."""
        try:
            doc = self._weather_records.find_one(
                {"shelter_id": shelter_id},
                sort=[("fetched_at", DESCENDING)],
            )
        except PyMongoError as exc:
            logger.error(
                "Failed to read latest weather record",
                extra={"collection": col.WEATHER_RECORDS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to retrieve latest weather record.") from exc

        return serialize_mongo_document(doc) if doc is not None else None

    def get_weather_history(
        self,
        shelter_id: str,
        *,
        limit: int = 30,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve historical `weather_records` snapshots for a shelter (newest first)."""
        bounded_limit = max(1, min(limit, 365))
        query: dict[str, Any] = {"shelter_id": shelter_id}
        if start_at is not None or end_at is not None:
            fetched_filter: dict[str, datetime] = {}
            if start_at is not None:
                fetched_filter["$gte"] = start_at
            if end_at is not None:
                fetched_filter["$lte"] = end_at
            query["fetched_at"] = fetched_filter

        try:
            cursor = (
                self._weather_records.find(query)
                .sort("fetched_at", DESCENDING)
                .limit(bounded_limit)
            )
            docs = list(cursor)
        except PyMongoError as exc:
            logger.error(
                "Failed to query weather history",
                extra={"collection": col.WEATHER_RECORDS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to retrieve weather history.") from exc

        return [serialize_mongo_document(doc) for doc in docs]

    def get_requirement_by_id(self, requirement_id: str) -> dict[str, Any] | None:
        """Read a single `shelter_requirements` document by its `_id`."""
        try:
            doc = self._requirements.find_one(_requirement_id_filter(requirement_id))
        except PyMongoError as exc:
            logger.error(
                "Failed to read shelter requirement",
                extra={"collection": col.SHELTER_REQUIREMENTS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to retrieve shelter requirement.") from exc

        return serialize_mongo_document(doc) if doc is not None else None

    def list_requirements_by_shelter(
        self,
        shelter_id: str,
        *,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """List `shelter_requirements` documents scoped to a single shelter."""
        return self.list_requirements(shelter_id=shelter_id, limit=limit)

    def create_requirement(
        self,
        document: ShelterRequirementDocument,
    ) -> dict[str, Any]:
        """Persist a new `shelter_requirements` document and return serialized record."""
        payload = dict(document)
        try:
            result = self._requirements.insert_one(payload)
        except PyMongoError as exc:
            logger.error(
                "Failed to create shelter requirement",
                extra={"collection": col.SHELTER_REQUIREMENTS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to create shelter requirement.") from exc

        payload["_id"] = result.inserted_id
        return serialize_mongo_document(payload)

    def update_requirement(
        self,
        requirement_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        """
        Partially update a `shelter_requirements` document by `_id`.
        Immutable identity fields (`_id`, `id`) are stripped automatically.
        """
        safe_updates = {
            key: value for key, value in updates.items() if key not in {"_id", "id"}
        }
        safe_updates.setdefault("updated_at", utc_now())

        try:
            doc = self._requirements.find_one_and_update(
                _requirement_id_filter(requirement_id),
                {"$set": safe_updates},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            logger.error(
                "Failed to update shelter requirement",
                extra={"collection": col.SHELTER_REQUIREMENTS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to update shelter requirement.") from exc

        return serialize_mongo_document(doc) if doc is not None else None

    def soft_close_requirement(
        self,
        requirement_id: str,
    ) -> dict[str, Any] | None:
        """
        Soft-close a requirement by setting `status='closed'` without physical deletion.

        Reservation Boundary:
            Do NOT assume a requirement can be closed merely because no reservation is
            visible inside Member 3 collections. Never query Member 2's `reservations`
            collection here. Reservation conflict checks (`409 Conflict`) belong in the
            Phase 8E.3 service layer via an injectable reservation port.
        """
        return self.update_requirement(
            requirement_id,
            {
                "status": RequirementStatus.CLOSED.value,
                "urgency_level": UrgencyLevel.LOW.value,
                "urgency_score": 0.0,
                "updated_at": utc_now(),
            },
        )

    def list_requirements(
        self,
        *,
        shelter_id: str | None = None,
        category: ItemCategory | str | None = None,
        status: RequirementStatus | str | None = None,
        urgency_level: UrgencyLevel | str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Query `shelter_requirements` with parameterized filters and deterministic sorting."""
        bounded_limit = max(1, min(limit, 500))
        query: dict[str, Any] = {}
        if shelter_id is not None:
            query["shelter_id"] = shelter_id
        if category is not None:
            query["category"] = (
                category.value if isinstance(category, ItemCategory) else ItemCategory(category).value
            )
        if status is not None:
            query["status"] = (
                status.value if isinstance(status, RequirementStatus) else RequirementStatus(status).value
            )
        if urgency_level is not None:
            query["urgency_level"] = (
                urgency_level.value
                if isinstance(urgency_level, UrgencyLevel)
                else UrgencyLevel(urgency_level).value
            )

        try:
            cursor = (
                self._requirements.find(query)
                .sort(
                    [
                        ("urgency_score", DESCENDING),
                        ("created_at", DESCENDING),
                        ("_id", ASCENDING),
                    ]
                )
                .limit(bounded_limit)
            )
            docs = list(cursor)
        except PyMongoError as exc:
            logger.error(
                "Failed to list shelter requirements",
                extra={"collection": col.SHELTER_REQUIREMENTS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to list shelter requirements.") from exc

        return [serialize_mongo_document(doc) for doc in docs]

    def update_requirement_weather_urgency(
        self,
        requirement_id: str,
        *,
        urgency_level: UrgencyLevel | str,
        urgency_score: float,
        is_cold_night_triggered: bool,
        is_weather_stale: bool,
        weather_updated_at: datetime | None,
        latest_weather_record_id: str | None = None,
    ) -> dict[str, Any] | None:
        """Persist recomputed weather-driven urgency fields for a single requirement."""
        level_value = (
            urgency_level.value
            if isinstance(urgency_level, UrgencyLevel)
            else UrgencyLevel(urgency_level).value
        )
        return self.update_requirement(
            requirement_id,
            {
                "urgency_level": level_value,
                "urgency_score": urgency_score,
                "is_cold_night_triggered": bool(is_cold_night_triggered),
                "is_weather_stale": bool(is_weather_stale),
                "weather_updated_at": weather_updated_at,
                "latest_weather_record_id": latest_weather_record_id,
                "updated_at": utc_now(),
            },
        )

    def aggregate_shelter_priorities(
        self,
        *,
        city: str | None = None,
        cold_night_only: bool = False,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """
        Aggregate per-shelter priority entries strictly from Member 3-owned collections
        (`shelter_requirements` and `weather_records`).

        Does NOT fabricate shelter profile details, donations, inventory, or reservations.
        Results are sorted deterministically by `urgency_score` DESC, `total_quantity_remaining` DESC,
        and `shelter_id` ASC.
        """
        bounded_limit = max(1, min(limit, 200))
        city_needle = city.strip().lower() if city and city.strip() else None

        try:
            active_docs = list(
                self._requirements.find({"status": {"$in": list(_ACTIVE_REQUIREMENT_STATUSES)}})
            )
        except PyMongoError as exc:
            logger.error(
                "Failed to query active requirements for priority aggregation",
                extra={"collection": col.SHELTER_REQUIREMENTS, "error_type": type(exc).__name__},
            )
            raise ShelterRepositoryError("Unable to aggregate shelter priorities.") from exc

        grouped: dict[str, dict[str, Any]] = {}
        for doc in active_docs:
            shelter_id = str(doc.get("shelter_id", ""))
            if not shelter_id:
                continue
            needed = max(0, int(doc.get("quantity_needed", 0)))
            fulfilled = max(0, int(doc.get("quantity_fulfilled", 0)))
            remaining = max(0, needed - fulfilled)
            score = float(doc.get("urgency_score", 0.0))
            level = str(doc.get("urgency_level", UrgencyLevel.LOW.value))
            cold_night = bool(doc.get("is_cold_night_triggered", False))
            stale = bool(doc.get("is_weather_stale", False))

            entry = grouped.get(shelter_id)
            if entry is None:
                grouped[shelter_id] = {
                    "shelter_id": shelter_id,
                    "urgency_score": score,
                    "urgency_level": level,
                    "is_cold_night_triggered": cold_night,
                    "is_weather_stale": stale,
                    "active_requirements_count": 1,
                    "total_quantity_needed": needed,
                    "total_quantity_fulfilled": fulfilled,
                    "total_quantity_remaining": remaining,
                    "latest_weather_record_id": doc.get("latest_weather_record_id"),
                    "weather_updated_at": doc.get("weather_updated_at"),
                    "min_forecast_temp_c": None,
                    "city": None,
                }
            else:
                entry["active_requirements_count"] += 1
                entry["total_quantity_needed"] += needed
                entry["total_quantity_fulfilled"] += fulfilled
                entry["total_quantity_remaining"] += remaining
                entry["is_cold_night_triggered"] = entry["is_cold_night_triggered"] or cold_night
                entry["is_weather_stale"] = entry["is_weather_stale"] or stale
                if score > entry["urgency_score"]:
                    entry["urgency_score"] = score
                    entry["urgency_level"] = level
                    if doc.get("latest_weather_record_id") is not None:
                        entry["latest_weather_record_id"] = doc.get("latest_weather_record_id")
                    if doc.get("weather_updated_at") is not None:
                        entry["weather_updated_at"] = doc.get("weather_updated_at")

        items: list[dict[str, Any]] = []
        for shelter_id, entry in grouped.items():
            latest_weather = self.get_latest_weather_record(shelter_id)
            if latest_weather is not None:
                entry["city"] = latest_weather.get("city")
                entry["min_forecast_temp_c"] = latest_weather.get("min_forecast_temp_c")
                entry["latest_weather_record_id"] = latest_weather.get(
                    "id", entry["latest_weather_record_id"]
                )
                entry["weather_updated_at"] = latest_weather.get(
                    "fetched_at", entry["weather_updated_at"]
                )
                if latest_weather.get("is_stale"):
                    entry["is_weather_stale"] = True

            if city_needle is not None:
                record_city = str(entry.get("city") or "").strip().lower()
                if record_city != city_needle:
                    continue
            if cold_night_only and not entry["is_cold_night_triggered"]:
                continue

            items.append(entry)

        items.sort(
            key=lambda item: (
                -float(item["urgency_score"]),
                -int(item["total_quantity_remaining"]),
                str(item["shelter_id"]),
            )
        )
        return items[:bounded_limit]
