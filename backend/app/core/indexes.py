"""Startup index aggregator across all modules (led by Member 2)."""

from __future__ import annotations

from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.core.powertools import logger
from app.modules.custody_ledger.repository import ensure_indexes as ensure_custody_ledger_indexes
from app.modules.identity.repository import ensure_indexes as ensure_identity_indexes
from app.modules.inventory.repository import ensure_indexes as ensure_inventory_indexes


def _ensure_shelter_module_indexes(db: Database) -> None:
    reqs = db["shelter_requirements"]
    reqs.create_index(
        [("status", ASCENDING), ("urgency_score", DESCENDING)],
        name="idx_sreq_status_urgency",
    )
    reqs.create_index([("shelter_id", ASCENDING), ("status", ASCENDING)], name="idx_sreq_shelter_status")

    weather = db["weather_records"]
    weather.create_index([("shelter_id", ASCENDING), ("fetched_at", DESCENDING)], name="idx_weather_shelter_fetched")


def ensure_all_indexes(db: Database) -> None:
    """Register indexes for all 4 modules."""
    ensure_identity_indexes(db)
    ensure_inventory_indexes(db)
    _ensure_shelter_module_indexes(db)
    ensure_custody_ledger_indexes(db)
    logger.info(
        "MongoDB indexes ensured",
        extra={"modules": ["identity", "inventory", "shelters", "custody_ledger"]},
    )
