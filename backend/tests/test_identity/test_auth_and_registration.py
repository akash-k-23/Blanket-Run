from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token, verify_password
from app.main import create_app
from app.modules.identity.constants import (
    DONORS_COLLECTION,
    SHELTERS_COLLECTION,
    USERS_COLLECTION,
)
from app.modules.identity.errors import ForbiddenError
from app.modules.identity.repository import DuplicateKeyError, IdentityRepository
from app.modules.identity.schemas import RegisterRequest
from app.modules.identity.service import IdentityService


def test_donor_registration_creates_user_and_pending_profile(
    client: TestClient,
    fake_db,
    donor_payload: dict,
):
    res = client.post("/api/v1/auth/register", json=donor_payload)
    assert res.status_code == 201, res.text
    body = res.json()

    assert body["user_id"].startswith("usr_")
    assert body["id"] == body["user_id"]
    assert body["profile_id"].startswith("dnr_")
    assert body["role"] == "DONOR"
    assert body["verification_status"] == "PENDING"
    assert body["is_active"] is True
    assert "password_hash" not in body
    assert body["donor_profile"]["donor_id"] == body["profile_id"]
    assert body["donor_profile"]["verification_status"] == "PENDING"

    stored_user = fake_db[USERS_COLLECTION].find_one({"_id": body["user_id"]})
    assert stored_user is not None
    assert stored_user["password_hash"] != donor_payload["password"]
    assert stored_user["password_hash"].startswith("$argon2")
    assert verify_password(donor_payload["password"], stored_user["password_hash"])
    assert not verify_password("WrongPassword!", stored_user["password_hash"])

    stored_donor = fake_db[DONORS_COLLECTION].find_one({"_id": body["profile_id"]})
    assert stored_donor is not None
    assert stored_donor["user_id"] == body["user_id"]
    assert stored_donor["verification_status"] == "PENDING"


def test_shelter_registration_creates_pending_profile_and_default_weather_state(
    client: TestClient,
    fake_db,
    shelter_payload: dict,
):
    res = client.post("/api/v1/auth/register", json=shelter_payload)
    assert res.status_code == 201, res.text
    body = res.json()

    assert body["user_id"].startswith("usr_")
    assert body["profile_id"].startswith("shl_")
    assert body["role"] == "SHELTER"
    assert body["verification_status"] == "PENDING"
    assert "password_hash" not in body

    shelter = body["shelter_profile"]
    assert shelter["shelter_id"] == body["profile_id"]
    assert shelter["verification_status"] == "PENDING"
    assert shelter["weather_state"]["current_weather_urgency"] == "LOW"
    assert shelter["weather_state"]["consecutive_lower_count"] == 0
    assert shelter["weather_state"]["consecutive_failures"] == 0

    stored_shelter = fake_db[SHELTERS_COLLECTION].find_one({"_id": body["profile_id"]})
    assert stored_shelter is not None
    assert stored_shelter["user_id"] == body["user_id"]


def test_duplicate_email_registration_rejected_case_insensitively(
    client: TestClient,
    donor_payload: dict,
):
    first = client.post("/api/v1/auth/register", json=donor_payload)
    assert first.status_code == 201

    duplicate = dict(donor_payload)
    duplicate["email"] = donor_payload["email"].upper()
    second = client.post("/api/v1/auth/register", json=duplicate)

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


def test_register_handles_concurrent_duplicate_email_error(fake_db, donor_payload: dict):
    repo = IdentityRepository(fake_db)
    service = IdentityService(repo)

    def _race_duplicate(doc):
        raise DuplicateKeyError("simulated concurrent email index violation")

    repo.create_user = _race_duplicate
    payload = RegisterRequest(**donor_payload)
    from app.modules.identity.errors import ConflictError

    with pytest.raises(ConflictError) as exc_info:
        service.register(payload)
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "EMAIL_ALREADY_EXISTS"


def test_register_rolls_back_user_if_profile_insert_fails(fake_db, donor_payload: dict):
    repo = IdentityRepository(fake_db)
    service = IdentityService(repo)

    original_create_donor = repo.create_donor

    def _boom(doc):
        raise DuplicateKeyError("simulated profile collision")

    repo.create_donor = _boom
    payload = RegisterRequest(**donor_payload)
    with pytest.raises(DuplicateKeyError):
        service.register(payload)

    repo.create_donor = original_create_donor
    assert repo.get_user_by_email(donor_payload["email"]) is None


def test_public_admin_registration_rejected(client: TestClient, donor_payload: dict):
    admin_attempt = dict(donor_payload)
    admin_attempt["role"] = "ADMIN"

    res = client.post("/api/v1/auth/register", json=admin_attempt)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"

    with pytest.raises(ValidationError):
        RegisterRequest(**admin_attempt)


def test_service_defense_in_depth_blocks_admin_role(fake_db, donor_payload: dict):
    service = IdentityService(IdentityRepository(fake_db))
    payload = RegisterRequest.model_construct(
        full_name=donor_payload["full_name"],
        email=donor_payload["email"],
        password=donor_payload["password"],
        phone=donor_payload["phone"],
        role="ADMIN",
        donor_profile=None,
        shelter_profile=None,
    )
    with pytest.raises(ForbiddenError):
        service.register(payload)


def test_login_success_and_jwt_claims(client: TestClient, fake_db, donor_payload: dict):
    reg_res = client.post("/api/v1/auth/register", json=donor_payload)
    assert reg_res.status_code == 201
    user_id = reg_res.json()["user_id"]

    res = client.post(
        "/api/v1/auth/login",
        json={
            "email": donor_payload["email"].upper(),
            "password": donor_payload["password"],
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()

    assert body["token_type"] == "bearer"
    assert body["expires_in_seconds"] == 30 * 60
    assert body["user"]["id"] == user_id
    assert body["user"]["role"] == "DONOR"
    assert "password_hash" not in body["user"]

    decoded = decode_access_token(body["access_token"])
    assert decoded["sub"] == user_id
    assert decoded["role"] == "DONOR"

    stored_user = fake_db[USERS_COLLECTION].find_one({"_id": user_id})
    assert stored_user is not None
    assert stored_user["last_login_at"] is not None


def test_login_rejects_wrong_password_and_unknown_email(
    client: TestClient,
    donor_payload: dict,
):
    assert client.post("/api/v1/auth/register", json=donor_payload).status_code == 201

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": donor_payload["email"], "password": "IncorrectPassword!"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"

    unknown_email = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.org", "password": donor_payload["password"]},
    )
    assert unknown_email.status_code == 401
    assert unknown_email.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_inactive_account_rejected_on_login_and_authenticated_request(
    client: TestClient,
    fake_db,
    donor_payload: dict,
):
    reg_res = client.post("/api/v1/auth/register", json=donor_payload)
    user_id = reg_res.json()["user_id"]
    token = client.post(
        "/api/v1/auth/login",
        json={"email": donor_payload["email"], "password": donor_payload["password"]},
    ).json()["access_token"]

    fake_db[USERS_COLLECTION].update_one({"_id": user_id}, {"$set": {"is_active": False}})

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": donor_payload["email"], "password": donor_payload["password"]},
    )
    assert login_res.status_code == 403
    assert login_res.json()["error"]["code"] == "USER_INACTIVE"

    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 403
    assert me_res.json()["error"]["code"] == "USER_INACTIVE"


def test_auth_me_validates_jwt_and_rejects_missing_tampered_expired(
    client: TestClient,
    donor_payload: dict,
):
    reg_res = client.post("/api/v1/auth/register", json=donor_payload)
    user_id = reg_res.json()["user_id"]
    valid_token = create_access_token(user_id=user_id, role="DONOR")

    ok = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    assert ok.status_code == 200
    assert ok.json()["user_id"] == user_id
    assert ok.json()["verification_status"] == "PENDING"
    assert "password_hash" not in ok.json()

    missing = client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "UNAUTHORIZED"

    malformed = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert malformed.status_code == 401
    assert malformed.json()["error"]["code"] == "UNAUTHORIZED"

    settings = get_settings()
    tampered = jwt.encode(
        {"sub": user_id, "role": "ADMIN"},
        "wrong-signing-secret-key-for-tamper-test",
        algorithm=settings.jwt_algorithm,
    )
    bad_sig = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tampered}"},
    )
    assert bad_sig.status_code == 401
    assert bad_sig.json()["error"]["code"] == "UNAUTHORIZED"

    expired = create_access_token(
        user_id=user_id,
        role="DONOR",
        expires_delta=timedelta(seconds=-5),
    )
    exp_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert exp_res.status_code == 401
    assert exp_res.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_ensure_indexes_registers_required_unique_and_compound_indexes(fake_db):
    user_indexes = fake_db[USERS_COLLECTION].indexes
    donor_indexes = fake_db[DONORS_COLLECTION].indexes
    shelter_indexes = fake_db[SHELTERS_COLLECTION].indexes

    assert any(idx["keys"] == [("email", 1)] and idx["unique"] for idx in user_indexes)
    assert any(idx["keys"] == [("role", 1), ("is_active", 1)] for idx in user_indexes)
    assert any(idx["keys"] == [("user_id", 1)] and idx["unique"] for idx in donor_indexes)
    assert any(idx["keys"] == [("user_id", 1)] and idx["unique"] for idx in shelter_indexes)
    assert any(
        idx["keys"]
        == [
            ("verification_status", 1),
            ("weather_state.current_weather_urgency", 1),
        ]
        for idx in shelter_indexes
    )
    assert any(
        idx["keys"] == [("city", 1), ("verification_status", 1)]
        for idx in shelter_indexes
    )


def test_missing_member2_database_provider_returns_503_honestly(donor_payload: dict):
    app = create_app()
    with TestClient(app) as raw_client:
        health = raw_client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["database"] == "not_configured"

        res = raw_client.post("/api/v1/auth/register", json=donor_payload)
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"
