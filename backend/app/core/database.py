"""Shared MongoDB connection manager & transaction helper (Member 2).

Supports both:
- Local single-node / multi-node MongoDB replica set (`rs0`): full multi-document ACID transactions.
- Standalone MongoDB Community Server: single-document atomic conditional updates with
  explicit warning logs (no false assumption that standalone supports transactions).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from pymongo import MongoClient
from pymongo.client_session import ClientSession
from pymongo.database import Database
from pymongo.errors import OperationFailure, PyMongoError

from app.core.config import get_settings
from app.core.powertools import logger

T = TypeVar("T")

_client: MongoClient | None = None
_transactions_supported: bool | None = None
_warned_standalone: bool = False


def get_mongo_client() -> MongoClient:
    """Return the process-wide singleton MongoClient (Lambda-safe connection reuse)."""
    global _client
    if _client is None:
        settings = get_settings()
        _client = MongoClient(
            settings.mongodb_uri,
            tz_aware=True,
            serverSelectionTimeoutMS=5000,
        )
    return _client


def get_db() -> Database:
    """Return the shared PyMongo Database instance required by all modules."""
    settings = get_settings()
    return get_mongo_client()[settings.mongodb_db_name]


def reset_client() -> None:
    """Close and reset cached client (used in tests or config reloads)."""
    global _client, _transactions_supported, _warned_standalone
    if _client is not None:
        _client.close()
    _client = None
    _transactions_supported = None
    _warned_standalone = False


def detect_transactions_support(client: MongoClient | None = None) -> bool:
    """Detect whether the connected MongoDB server supports multi-document transactions."""
    global _transactions_supported, _warned_standalone

    settings = get_settings()
    mode = settings.mongodb_transactions_enabled.strip().lower()
    if mode == "false":
        return False

    if _transactions_supported is not None and client is None:
        return _transactions_supported

    target_client = client or get_mongo_client()
    try:
        hello = target_client.admin.command("hello")
        is_replica_set = bool(hello.get("setName")) or hello.get("msg") == "isdbgrid"
    except PyMongoError:
        is_replica_set = False

    if client is None:
        _transactions_supported = is_replica_set

    if not is_replica_set and not _warned_standalone:
        _warned_standalone = True
        logger.warning(
            "Running without multi-document transactions (standalone MongoDB detected). "
            "Single-document atomic conditional updates remain active; enable replica set "
            "rs0 for full multi-document ACID transactions across inventory and ledger.",
            extra={"mongodb_mode": "standalone"},
        )

    return is_replica_set


def transactions_enabled() -> bool:
    """Convenience helper reporting current transaction mode."""
    return detect_transactions_support()


def run_with_optional_transaction(
    db: Database,
    fn: Callable[[ClientSession | None], T],
    *,
    force_standalone: bool = False,
) -> tuple[T, bool]:
    """Execute `fn(session)` inside a MongoDB transaction when supported.

    Returns `(result, used_transaction)`.
    When running on standalone MongoDB (or `force_standalone=True`), invokes `fn(None)`
    so callers can rely on single-document atomic guards and compensating rollbacks.
    """
    if force_standalone:
        return fn(None), False

    client = db.client
    use_tx = False
    settings = get_settings()
    mode = settings.mongodb_transactions_enabled.strip().lower()

    if mode != "false" and isinstance(client, MongoClient):
        use_tx = detect_transactions_support(client if client is not _client else None)

    if not use_tx:
        return fn(None), False

    try:
        with client.start_session() as session:
            with session.start_transaction():
                result = fn(session)
                return result, True
    except OperationFailure as exc:
        # Handle misconfigured "true" mode against standalone servers safely.
        if exc.code in (20, 263) or "replica set" in str(exc).lower():
            logger.warning(
                "MongoDB rejected multi-document transaction; falling back to standalone atomic updates.",
                extra={"error_code": exc.code},
            )
            return fn(None), False
        raise
