"""Startup index aggregator across all modules (led by Member 2)."""

from __future__ import annotations

from pymongo.database import Database

from app.core.powertools import logger
from app.modules.identity.repository import ensure_indexes as ensure_identity_indexes
from app.modules.inventory.repository import ensure_indexes as ensure_inventory_indexes


def ensure_all_indexes(db: Database) -> None:
    """Register indexes for all active modules.

    Members 3 and 4 plug their `ensure_indexes(db)` calls here during integration.
    """
    ensure_identity_indexes(db)
    ensure_inventory_indexes(db)
    logger.info("MongoDB indexes ensured", extra={"modules": ["identity", "inventory"]})
