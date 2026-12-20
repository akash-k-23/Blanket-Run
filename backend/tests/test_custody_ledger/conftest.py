"""Shared test fixtures for Member 4 (`test_custody_ledger`).

Includes a thread-safe in-memory MongoDB-compatible fake supporting:
- atomic `find_one_and_update` under `RLock`
- unique, sparse-unique, and `partialFilterExpression` unique indexes
- `$inc`, `$set`, `$lt`, `$lte`, `$gt`, `$gte`, `$in`, `$ne`, dot-notation filtering
- `sort`, `skip`, `limit`, `count_documents`, `insert_one`, `update_one`, `update_many`, `replace_one`
So ALL tests including concurrency race tests and tamper tests execute fast and deterministically.
"""

from __future__ import annotations

import copy
import re
import threading
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.modules.custody_ledger.constants import (
    ActorRole,
    DONORS_COLLECTION,
    INVENTORY_LOTS_COLLECTION,
    LedgerEventType,
    RESERVATIONS_COLLECTION,
    SHELTERS_COLLECTION,
    SHELTER_REQUESTS_COLLECTION,
    utc_now,
)
from app.modules.custody_ledger.dependencies import (
    get_clock,
    get_current_user,
    get_database,
    get_inventory_service,
    get_otp_pepper,
    get_request_service,
)
from app.modules.custody_ledger.errors import CustodyLedgerError
from app.modules.custody_ledger.repository import LedgerRepository, ensure_indexes
from app.modules.custody_ledger.router import router as custody_router
from app.modules.custody_ledger.service import LedgerService
from app.modules.custody_ledger.stubs import AuthenticatedActor, DirectDbInventoryAdapter

TEST_OTP_PEPPER = "test-otp-pepper-for-member4-hmac-sha256-32chars"


class FakeDuplicateKeyError(Exception):
    """Raised when an in-memory unique or partial unique index constraint is violated."""


class _UpdateResult:
    def __init__(self, matched_count: int, modified_count: int) -> None:
        self.matched_count = matched_count
        self.modified_count = modified_count


def _get_nested(doc: dict[str, Any], dotted_key: str) -> Any:
    current: Any = doc
    for part in dotted_key.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _matches(doc: dict[str, Any], filt: dict[str, Any]) -> bool:
    for key, cond in filt.items():
        actual = _get_nested(doc, key) if "." in key else doc.get(key)
        if isinstance(cond, dict):
            for op, expected in cond.items():
                if op == "$gte":
                    if actual is None or actual < expected:
                        return False
                elif op == "$gt":
                    if actual is None or actual <= expected:
                        return False
                elif op == "$lte":
                    if actual is None or actual > expected:
                        return False
                elif op == "$lt":
                    if actual is None or actual >= expected:
                        return False
                elif op == "$in":
                    if actual not in expected:
                        return False
                elif op == "$ne":
                    if actual == expected:
                        return False
                else:
                    raise NotImplementedError(f"Unsupported filter operator: {op}")
        else:
            if actual != cond:
                return False
    return True


def _apply_update(doc: dict[str, Any], update: dict[str, Any]) -> None:
    if "$set" in update:
        for k, v in update["$set"].items():
            doc[k] = copy.deepcopy(v)
    if "$inc" in update:
        for k, v in update["$inc"].items():
            doc[k] = int(doc.get(k, 0)) + int(v)


class FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key: str, direction: int = 1) -> "FakeCursor":
        reverse = direction < 0
        self._docs.sort(
            key=lambda d: (
                d.get(key) is None,
                d.get(key) if d.get(key) is not None else "",
            ),
            reverse=reverse,
        )
        return self

    def skip(self, count: int) -> "FakeCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "FakeCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(copy.deepcopy(self._docs))


class FakeCollection:
    def __init__(self, name: str) -> None:
        self.name = name
        self._docs: list[dict[str, Any]] = []
        self._indexes: list[dict[str, Any]] = []
        self._lock = threading.RLock()

    def create_index(
        self,
        keys: list[tuple[str, int]],
        *,
        unique: bool = False,
        sparse: bool = False,
        partialFilterExpression: dict[str, Any] | None = None,
        name: str | None = None,
    ) -> str:
        with self._lock:
            self._indexes.append(
                {
                    "keys": [k for k, _ in keys],
                    "unique": unique,
                    "sparse": sparse,
                    "partial": partialFilterExpression,
                    "name": name or "_".join(k for k, _ in keys),
                }
            )
            return name or "idx"

    def _check_unique_constraints(
        self, candidate: dict[str, Any], *, ignore_id: Any = None
    ) -> None:
        # _id uniqueness
        cid = candidate.get("_id")
        for existing in self._docs:
            if existing.get("_id") == cid and existing.get("_id") != ignore_id:
                raise FakeDuplicateKeyError(f"Duplicate _id: {cid}")

        for idx in self._indexes:
            if not idx["unique"]:
                continue
            partial = idx["partial"]
            if partial and not _matches(candidate, partial):
                continue
            key_tuple = tuple(candidate.get(k) for k in idx["keys"])
            if idx["sparse"] and all(v is None for v in key_tuple):
                continue
            for existing in self._docs:
                if ignore_id is not None and existing.get("_id") == ignore_id:
                    continue
                if partial and not _matches(existing, partial):
                    continue
                other_tuple = tuple(existing.get(k) for k in idx["keys"])
                if key_tuple == other_tuple:
                    raise FakeDuplicateKeyError(
                        f"Duplicate key on index {idx['name']} ({idx['keys']}={key_tuple})"
                    )

    def insert_one(self, doc: dict[str, Any], session: Any = None):
        with self._lock:
            stored = copy.deepcopy(doc)
            self._check_unique_constraints(stored)
            self._docs.append(stored)
            return stored

    def find_one(self, filt: dict[str, Any], session: Any = None) -> dict[str, Any] | None:
        with self._lock:
            for doc in self._docs:
                if _matches(doc, filt):
                    return copy.deepcopy(doc)
            return None

    def find(self, filt: dict[str, Any] | None = None, session: Any = None) -> FakeCursor:
        with self._lock:
            filt = filt or {}
            matched = [copy.deepcopy(d) for d in self._docs if _matches(d, filt)]
            return FakeCursor(matched)

    def count_documents(self, filt: dict[str, Any] | None = None) -> int:
        with self._lock:
            filt = filt or {}
            return sum(1 for d in self._docs if _matches(d, filt))

    def find_one_and_update(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
        return_document: Any = True,
        session: Any = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            for doc in self._docs:
                if _matches(doc, filt):
                    before = copy.deepcopy(doc)
                    candidate = copy.deepcopy(doc)
                    _apply_update(candidate, update)
                    self._check_unique_constraints(candidate, ignore_id=doc.get("_id"))
                    doc.clear()
                    doc.update(candidate)
                    want_after = bool(return_document)
                    return copy.deepcopy(doc) if want_after else before
            return None

    def update_one(
        self, filt: dict[str, Any], update: dict[str, Any], session: Any = None
    ) -> _UpdateResult:
        with self._lock:
            for doc in self._docs:
                if _matches(doc, filt):
                    candidate = copy.deepcopy(doc)
                    _apply_update(candidate, update)
                    self._check_unique_constraints(candidate, ignore_id=doc.get("_id"))
                    doc.clear()
                    doc.update(candidate)
                    return _UpdateResult(1, 1)
            return _UpdateResult(0, 0)

    def update_many(
        self, filt: dict[str, Any], update: dict[str, Any], session: Any = None
    ) -> _UpdateResult:
        with self._lock:
            count = 0
            for doc in self._docs:
                if _matches(doc, filt):
                    _apply_update(doc, update)
                    count += 1
            return _UpdateResult(count, count)

    def replace_one(
        self, filt: dict[str, Any], replacement: dict[str, Any], session: Any = None
    ) -> _UpdateResult:
        with self._lock:
            for doc in self._docs:
                if _matches(doc, filt):
                    stored = copy.deepcopy(replacement)
                    self._check_unique_constraints(stored, ignore_id=doc.get("_id"))
                    doc.clear()
                    doc.update(stored)
                    return _UpdateResult(1, 1)
            return _UpdateResult(0, 0)

    def delete_one(self, filt: dict[str, Any]) -> None:
        """Exposed strictly for tamper-test simulation inside tests."""
        with self._lock:
            for idx, doc in enumerate(self._docs):
                if _matches(doc, filt):
                    del self._docs[idx]
                    return


class FakeDatabase:
    def __init__(self) -> None:
        self._collections: dict[str, FakeCollection] = {}
        self._lock = threading.RLock()

    def __getitem__(self, name: str) -> FakeCollection:
        with self._lock:
            if name not in self._collections:
                self._collections[name] = FakeCollection(name)
            return self._collections[name]


class MutableClock:
    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2026, 12, 20, 4, 0, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.current

    def advance(self, **kwargs) -> datetime:
        self.current = self.current + timedelta(**kwargs)
        return self.current


class RecordingRequestService:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def sync_request_counters(
        self,
        session: Any,
        request_id: str,
        *,
        delta_reserved: int = 0,
        delta_in_transit: int = 0,
        delta_delivered: int = 0,
    ) -> dict[str, Any] | None:
        call = {
            "request_id": request_id,
            "delta_reserved": delta_reserved,
            "delta_in_transit": delta_in_transit,
            "delta_delivered": delta_delivered,
        }
        self.calls.append(call)
        return call


@pytest.fixture()
def clock() -> MutableClock:
    return MutableClock()


@pytest.fixture()
def fake_db() -> FakeDatabase:
    db = FakeDatabase()
    ensure_indexes(db)
    return db


@pytest.fixture()
def actors() -> dict[str, AuthenticatedActor]:
    return {
        "donor": AuthenticatedActor(
            user_id="usr_donor_1",
            role=ActorRole.DONOR.value,
            email="donor@example.org",
            profile_id="dnr_001",
            verification_status="VERIFIED",
        ),
        "other_donor": AuthenticatedActor(
            user_id="usr_donor_2",
            role=ActorRole.DONOR.value,
            email="donor2@example.org",
            profile_id="dnr_002",
            verification_status="VERIFIED",
        ),
        "shelter": AuthenticatedActor(
            user_id="usr_shelter_1",
            role=ActorRole.SHELTER.value,
            email="shelter@example.org",
            profile_id="shl_001",
            verification_status="VERIFIED",
        ),
        "admin": AuthenticatedActor(
            user_id="usr_admin_1",
            role=ActorRole.ADMIN.value,
            email="admin@example.org",
            profile_id=None,
            verification_status="VERIFIED",
        ),
        "admin2": AuthenticatedActor(
            user_id="usr_admin_2",
            role=ActorRole.ADMIN.value,
            email="admin2@example.org",
            profile_id=None,
            verification_status="VERIFIED",
        ),
    }


@pytest.fixture()
def seeded_env(fake_db: FakeDatabase, clock: MutableClock, actors: dict[str, AuthenticatedActor]):
    """Seed 1 lot of 50 blankets with 18 reserved for shelter shl_001 + matching ledger entries."""
    now = clock()
    fake_db[DONORS_COLLECTION].insert_one(
        {"_id": "dnr_001", "verification_status": "VERIFIED"}
    )
    fake_db[SHELTERS_COLLECTION].insert_one(
        {
            "_id": "shl_001",
            "verification_status": "VERIFIED",
            "weather_state": {"current_weather_urgency": "CRITICAL"},
        }
    )
    fake_db[SHELTER_REQUESTS_COLLECTION].insert_one(
        {"_id": "req_001", "shelter_id": "shl_001", "status": "OPEN"}
    )
    fake_db[INVENTORY_LOTS_COLLECTION].insert_one(
        {
            "_id": "lot_001",
            "donor_id": "dnr_001",
            "item_type": "BLANKET",
            "total_registered_qty": 50,
            "available_qty": 32,
            "reserved_qty": 18,
            "in_transit_qty": 0,
            "delivered_qty": 0,
            "unaccounted_qty": 0,
            "withdrawn_qty": 0,
            "lost_qty": 0,
            "version": 2,
            "status": "OPEN",
            "created_at": now,
            "updated_at": now,
        }
    )
    fake_db[RESERVATIONS_COLLECTION].insert_one(
        {
            "_id": "res_001",
            "lot_id": "lot_001",
            "donor_id": "dnr_001",
            "shelter_id": "shl_001",
            "shelter_request_id": "req_001",
            "item_type": "BLANKET",
            "reserved_qty": 18,
            "dispatched_qty": 0,
            "released_qty": 0,
            "status": "ACTIVE",
            "idempotency_key": "seed-res-001",
            "created_at": now,
            "updated_at": now,
        }
    )

    ledger_svc = LedgerService(LedgerRepository(fake_db), clock=clock)
    ledger_svc.append_event(
        None,
        event_type=LedgerEventType.LOT_REGISTERED.value,
        actor_user_id="usr_donor_1",
        actor_role="DONOR",
        lot_id="lot_001",
        donor_id="dnr_001",
        qty_deltas={"available": 50},
        metadata={"item_type": "BLANKET", "total_registered_qty": 50},
    )
    ledger_svc.append_event(
        None,
        event_type=LedgerEventType.STOCK_RESERVED.value,
        actor_user_id="usr_donor_1",
        actor_role="DONOR",
        lot_id="lot_001",
        shelter_id="shl_001",
        donor_id="dnr_001",
        reservation_id="res_001",
        qty_deltas={"available": -18, "reserved": 18},
        metadata={"reserved_qty": 18},
    )
    return {
        "db": fake_db,
        "clock": clock,
        "actors": actors,
        "lot_id": "lot_001",
        "reservation_id": "res_001",
    }


@pytest.fixture()
def api_client_factory(seeded_env):
    """Build a FastAPI TestClient allowing caller switching via `client.as_actor(key)`."""
    db = seeded_env["db"]
    clock = seeded_env["clock"]
    actors = seeded_env["actors"]
    request_service = RecordingRequestService()

    app = FastAPI()

    @app.middleware("http")
    async def attach_corr(request: Request, call_next):
        request.state.correlation_id = request.headers.get("X-Correlation-ID", "corr-test")
        return await call_next(request)

    @app.exception_handler(CustodyLedgerError)
    async def handle_err(request: Request, exc: CustodyLedgerError):
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_payload(correlation_id=getattr(request.state, "correlation_id", None)),
        )

    app.include_router(custody_router, prefix="/api/v1")

    active_holder = {"actor": actors["donor"]}

    app.dependency_overrides[get_database] = lambda: db
    app.dependency_overrides[get_clock] = lambda: clock
    app.dependency_overrides[get_otp_pepper] = lambda: TEST_OTP_PEPPER
    app.dependency_overrides[get_inventory_service] = lambda: DirectDbInventoryAdapter(db)
    app.dependency_overrides[get_request_service] = lambda: request_service
    app.dependency_overrides[get_current_user] = lambda: active_holder["actor"]

    client = TestClient(app)

    def as_actor(role_key: str) -> TestClient:
        active_holder["actor"] = actors[role_key]
        return client

    client.as_actor = as_actor  # type: ignore[attr-defined]
    client.request_service = request_service  # type: ignore[attr-defined]
    client.db = db  # type: ignore[attr-defined]
    client.clock = clock  # type: ignore[attr-defined]
    client.actors = actors  # type: ignore[attr-defined]
    return client
