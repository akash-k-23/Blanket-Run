from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.modules.identity.constants import (
    DONORS_COLLECTION,
    SHELTERS_COLLECTION,
    USERS_COLLECTION,
    UserRole,
    utc_now,
)
from app.modules.identity.dependencies import get_database
from app.modules.identity.repository import ensure_indexes


def _get_nested(doc: dict[str, Any], dotted_key: str) -> Any:
    current: Any = doc
    for part in dotted_key.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def _matches_filter(doc: dict[str, Any], filt: dict[str, Any]) -> bool:
    for key, expected in filt.items():
        actual = _get_nested(doc, key)
        if actual != expected:
            return False
    return True


@dataclass
class _InsertOneResult:
    inserted_id: Any


@dataclass
class _UpdateResult:
    matched_count: int
    modified_count: int


@dataclass
class _DeleteResult:
    deleted_count: int


class InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key: str, direction: int = ASCENDING) -> InMemoryCursor:
        reverse = direction == DESCENDING
        self._docs.sort(
            key=lambda d: (_get_nested(d, key) is None, _get_nested(d, key)),
            reverse=reverse,
        )
        return self

    def __iter__(self):
        return iter(self._docs)


class InMemoryCollection:
    """Minimal isolated PyMongo-compatible collection strictly for unit/API tests."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._docs: list[dict[str, Any]] = []
        self.indexes: list[dict[str, Any]] = [
            {"keys": [("_id", ASCENDING)], "unique": True}
        ]

    def create_index(
        self,
        keys: list[tuple[str, int]],
        unique: bool = False,
        **kwargs: Any,
    ) -> str:
        index_spec = {"keys": list(keys), "unique": unique, **kwargs}
        if index_spec not in self.indexes:
            self.indexes.append(index_spec)
        return "_".join(f"{k}_{d}" for k, d in keys)

    def _check_unique(
        self,
        candidate: dict[str, Any],
        ignore_id: Any = None,
    ) -> None:
        for index in self.indexes:
            if not index.get("unique"):
                continue
            key_fields = [k for k, _ in index["keys"]]
            cand_vals = tuple(_get_nested(candidate, k) for k in key_fields)
            for existing in self._docs:
                if ignore_id is not None and existing.get("_id") == ignore_id:
                    continue
                exist_vals = tuple(_get_nested(existing, k) for k in key_fields)
                if exist_vals == cand_vals:
                    raise DuplicateKeyError(
                        f"Duplicate key error on {self.name} index {key_fields}"
                    )

    def insert_one(self, document: dict[str, Any]) -> _InsertOneResult:
        doc = copy.deepcopy(document)
        self._check_unique(doc)
        self._docs.append(doc)
        return _InsertOneResult(inserted_id=doc["_id"])

    def find_one(self, filt: dict[str, Any]) -> dict[str, Any] | None:
        for doc in self._docs:
            if _matches_filter(doc, filt):
                return copy.deepcopy(doc)
        return None

    def find(self, filt: dict[str, Any] | None = None) -> InMemoryCursor:
        filt = filt or {}
        matched = [
            copy.deepcopy(doc) for doc in self._docs if _matches_filter(doc, filt)
        ]
        return InMemoryCursor(matched)

    def update_one(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
    ) -> _UpdateResult:
        for doc in self._docs:
            if _matches_filter(doc, filt):
                candidate = copy.deepcopy(doc)
                if "$set" in update:
                    candidate.update(copy.deepcopy(update["$set"]))
                self._check_unique(candidate, ignore_id=doc.get("_id"))
                doc.clear()
                doc.update(candidate)
                return _UpdateResult(matched_count=1, modified_count=1)
        return _UpdateResult(matched_count=0, modified_count=0)

    def find_one_and_update(
        self,
        filt: dict[str, Any],
        update: dict[str, Any],
        return_document: ReturnDocument = ReturnDocument.BEFORE,
    ) -> dict[str, Any] | None:
        for doc in self._docs:
            if _matches_filter(doc, filt):
                before = copy.deepcopy(doc)
                candidate = copy.deepcopy(doc)
                if "$set" in update:
                    candidate.update(copy.deepcopy(update["$set"]))
                self._check_unique(candidate, ignore_id=doc.get("_id"))
                doc.clear()
                doc.update(candidate)
                return copy.deepcopy(doc) if return_document == ReturnDocument.AFTER else before
        return None

    def delete_one(self, filt: dict[str, Any]) -> _DeleteResult:
        for idx, doc in enumerate(self._docs):
            if _matches_filter(doc, filt):
                del self._docs[idx]
                return _DeleteResult(deleted_count=1)
        return _DeleteResult(deleted_count=0)


class InMemoryDatabase:
    def __init__(self) -> None:
        self._collections: dict[str, InMemoryCollection] = {}

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._collections:
            self._collections[name] = InMemoryCollection(name)
        return self._collections[name]


@pytest.fixture(autouse=True)
def configure_test_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-for-identity-suite-only-32bytes")
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def fake_db() -> InMemoryDatabase:
    db = InMemoryDatabase()
    ensure_indexes(db)
    return db


@pytest.fixture
def client(fake_db: InMemoryDatabase) -> TestClient:
    app = create_app()

    def _override_get_database():
        yield fake_db

    app.dependency_overrides[get_database] = _override_get_database
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def donor_payload() -> dict[str, Any]:
    return {
        "full_name": "Asha Menon",
        "email": "asha.donor@example.org",
        "password": "StrongPassword123!",
        "phone": "+91-9800000001",
        "role": "DONOR",
        "donor_profile": {
            "display_name": "Warm Hearts Drive",
            "donor_type": "ORGANIZATION",
            "contact_phone": "+91-9800000001",
            "city": "New Delhi",
            "organization_reg_no": "CLUB-2026-112",
        },
    }


@pytest.fixture
def shelter_payload() -> dict[str, Any]:
    return {
        "full_name": "Meera Nair",
        "email": "meera.shelter@example.org",
        "password": "StrongPassword123!",
        "phone": "+91-9811112222",
        "role": "SHELTER",
        "shelter_profile": {
            "organization_name": "Northgate Winter Shelter",
            "registration_number": "NGO-DL-2021-0491",
            "contact_name": "Meera Nair",
            "contact_phone": "+91-9811112222",
            "address_text": "14 Station Road, Civil Lines",
            "city": "New Delhi",
            "state": "Delhi",
            "postal_code": "110054",
            "latitude": 28.6814,
            "longitude": 77.2219,
            "capacity_beds": 120,
        },
    }


@pytest.fixture
def admin_credentials(fake_db: InMemoryDatabase) -> dict[str, Any]:
    now = utc_now()
    admin_id = "usr_admin-test-0001"
    admin_email = "admin@blanketrun.org"
    admin_password = "AdminPassword123!"
    fake_db[USERS_COLLECTION].insert_one(
        {
            "_id": admin_id,
            "email": admin_email,
            "password_hash": hash_password(admin_password),
            "full_name": "Platform Admin",
            "phone": "+91-9000000000",
            "role": UserRole.ADMIN.value,
            "profile_id": None,
            "is_active": True,
            "last_login_at": None,
            "created_at": now,
            "updated_at": now,
        }
    )
    token = create_access_token(user_id=admin_id, role=UserRole.ADMIN.value)
    return {
        "user_id": admin_id,
        "email": admin_email,
        "password": admin_password,
        "headers": {"Authorization": f"Bearer {token}"},
    }


def register_and_login(
    client: TestClient,
    payload: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    reg_res = client.post("/api/v1/auth/register", json=payload)
    assert reg_res.status_code == 201, reg_res.text
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )
    assert login_res.status_code == 200, login_res.text
    login_data = login_res.json()
    headers = {"Authorization": f"Bearer {login_data['access_token']}"}
    return reg_res.json(), login_data, headers


__all__ = [
    "DONORS_COLLECTION",
    "SHELTERS_COLLECTION",
    "USERS_COLLECTION",
    "register_and_login",
]
