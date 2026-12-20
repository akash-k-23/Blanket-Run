import copy

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.identity.constants import SYSTEM_SETTINGS_COLLECTION, POLICY_CONFIG_ID
from app.modules.identity.dependencies import (
    get_database,
    require_verified_donor,
    require_verified_shelter,
)
from app.modules.identity.errors import DonorNotVerifiedError, NotFoundError, ShelterNotVerifiedError
from app.modules.identity.repository import IdentityRepository
from app.modules.identity.service import IdentityService
from tests.test_identity.conftest import register_and_login


def test_required_api_v1_routes_are_registered(client: TestClient):
    openapi_paths = client.app.openapi()["paths"]
    route_methods = {
        (path, method.upper())
        for path, ops in openapi_paths.items()
        for method in ops.keys()
    }
    expected = {
        ("/api/v1/auth/register", "POST"),
        ("/api/v1/auth/login", "POST"),
        ("/api/v1/auth/me", "GET"),
        ("/api/v1/identity/profile", "GET"),
        ("/api/v1/identity/profile", "PATCH"),
        ("/api/v1/admin/verifications/pending", "GET"),
        ("/api/v1/admin/verifications/{shelter_id}", "PATCH"),
        ("/api/v1/donors/profile", "POST"),
        ("/api/v1/donors/profile/me", "GET"),
        ("/api/v1/donors/profile/me", "PATCH"),
        ("/api/v1/donors/{donor_id}", "GET"),
        ("/api/v1/shelters/profile", "POST"),
        ("/api/v1/shelters/profile/me", "GET"),
        ("/api/v1/shelters/profile/me", "PATCH"),
        ("/api/v1/shelters", "GET"),
        ("/api/v1/shelters/{shelter_id}", "GET"),
        ("/api/v1/admin/shelters/{shelter_id}/verify", "POST"),
        ("/api/v1/admin/donors/{donor_id}/verify", "POST"),
    }
    assert expected.issubset(route_methods)


def test_identity_profile_get_and_update_allowed_fields(
    client: TestClient,
    donor_payload: dict,
):
    reg, _, headers = register_and_login(client, donor_payload)

    get_res = client.get("/api/v1/identity/profile", headers=headers)
    assert get_res.status_code == 200
    body = get_res.json()
    assert body["user"]["user_id"] == reg["user_id"]
    assert body["donor_profile"]["donor_id"] == reg["profile_id"]
    assert body["shelter_profile"] is None
    assert "password_hash" not in body["user"]

    patch_res = client.patch(
        "/api/v1/identity/profile",
        headers=headers,
        json={
            "full_name": "Asha M.",
            "phone": "+91-9999999999",
            "donor_profile": {
                "display_name": "Warm Hearts Foundation",
                "city": "Gurugram",
            },
        },
    )
    assert patch_res.status_code == 200, patch_res.text
    updated = patch_res.json()
    assert updated["user"]["full_name"] == "Asha M."
    assert updated["user"]["phone"] == "+91-9999999999"
    assert updated["donor_profile"]["display_name"] == "Warm Hearts Foundation"
    assert updated["donor_profile"]["city"] == "Gurugram"
    assert updated["donor_profile"]["verification_status"] == "PENDING"


@pytest.mark.parametrize(
    "forbidden_body",
    [
        {"role": "ADMIN"},
        {"is_active": False},
        {"verification_status": "VERIFIED"},
        {"donor_profile": {"verification_status": "VERIFIED"}},
        {"donor_profile": {"verified_by": "usr_admin"}},
    ],
)
def test_profile_update_blocks_protected_fields(
    client: TestClient,
    donor_payload: dict,
    forbidden_body: dict,
):
    _, _, headers = register_and_login(client, donor_payload)
    res = client.patch("/api/v1/identity/profile", headers=headers, json=forbidden_body)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_role_mismatch_and_idor_ownership_guards(
    client: TestClient,
    donor_payload: dict,
    shelter_payload: dict,
    admin_credentials: dict,
):
    donor_a, _, donor_a_headers = register_and_login(client, donor_payload)

    donor_b_payload = copy.deepcopy(donor_payload)
    donor_b_payload["email"] = "donor.b@example.org"
    donor_b, _, _ = register_and_login(client, donor_b_payload)

    shelter_a, _, shelter_a_headers = register_and_login(client, shelter_payload)

    shelter_b_payload = copy.deepcopy(shelter_payload)
    shelter_b_payload["email"] = "shelter.b@example.org"
    shelter_b_payload["shelter_profile"]["organization_name"] = "Southside Shelter"
    shelter_b, _, _ = register_and_login(client, shelter_b_payload)

    # Donor cannot edit shelter profile or call shelter endpoints
    assert (
        client.patch(
            "/api/v1/identity/profile",
            headers=donor_a_headers,
            json={"shelter_profile": {"city": "Noida"}},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/shelters/profile/me", headers=donor_a_headers).status_code == 403

    # Shelter cannot edit donor profile or call donor endpoints
    assert (
        client.patch(
            "/api/v1/identity/profile",
            headers=shelter_a_headers,
            json={"donor_profile": {"city": "Noida"}},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/donors/profile/me", headers=shelter_a_headers).status_code == 403

    # Donor A cannot view Donor B (IDOR blocked); Admin can view Donor B
    assert (
        client.get(
            f"/api/v1/donors/{donor_b['profile_id']}",
            headers=donor_a_headers,
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/donors/{donor_b['profile_id']}",
            headers=admin_credentials["headers"],
        ).status_code
        == 200
    )

    # Unverified Shelter B cannot be viewed by Donor A or Shelter A
    assert (
        client.get(
            f"/api/v1/shelters/{shelter_b['profile_id']}",
            headers=donor_a_headers,
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/shelters/{shelter_b['profile_id']}",
            headers=shelter_a_headers,
        ).status_code
        == 403
    )

    # Owner and Admin can view full unverified shelter detail
    owner_view = client.get(
        f"/api/v1/shelters/{shelter_a['profile_id']}",
        headers=shelter_a_headers,
    )
    assert owner_view.status_code == 200
    assert "registration_number" in owner_view.json()

    admin_view = client.get(
        f"/api/v1/shelters/{shelter_b['profile_id']}",
        headers=admin_credentials["headers"],
    )
    assert admin_view.status_code == 200
    assert admin_view.json()["shelter_id"] == shelter_b["profile_id"]


def test_admin_verification_approve_reject_and_guards(
    client: TestClient,
    donor_payload: dict,
    shelter_payload: dict,
    admin_credentials: dict,
):
    donor_reg, _, donor_headers = register_and_login(client, donor_payload)
    shelter_a, _, shelter_a_headers = register_and_login(client, shelter_payload)

    shelter_b_payload = copy.deepcopy(shelter_payload)
    shelter_b_payload["email"] = "shelter.reject@example.org"
    shelter_b_payload["shelter_profile"]["organization_name"] = "Westgate Shelter"
    shelter_b_payload["shelter_profile"]["city"] = "Jaipur"
    shelter_b, _, _ = register_and_login(client, shelter_b_payload)

    admin_headers = admin_credentials["headers"]

    # Unauthorized verification attempts blocked
    assert (
        client.get("/api/v1/admin/verifications/pending", headers=donor_headers).status_code
        == 403
    )
    assert (
        client.get("/api/v1/admin/verifications/pending", headers=shelter_a_headers).status_code
        == 403
    )
    assert client.get("/api/v1/admin/verifications/pending").status_code == 401
    assert (
        client.patch(
            f"/api/v1/admin/verifications/{shelter_a['profile_id']}",
            headers=donor_headers,
            json={"decision": "APPROVE"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/admin/verifications/{shelter_a['profile_id']}",
            headers=shelter_a_headers,
            json={"decision": "APPROVE"},
        ).status_code
        == 403
    )

    # Admin lists pending queue
    pending_res = client.get("/api/v1/admin/verifications/pending", headers=admin_headers)
    assert pending_res.status_code == 200
    pending = pending_res.json()
    assert pending["total_pending"] == 3
    assert len(pending["shelters"]) == 2
    assert len(pending["donors"]) == 1

    # Rejection without or with short reason fails (422)
    no_reason = client.patch(
        f"/api/v1/admin/verifications/{shelter_b['profile_id']}",
        headers=admin_headers,
        json={"decision": "REJECT"},
    )
    assert no_reason.status_code == 422

    short_reason = client.patch(
        f"/api/v1/admin/verifications/{shelter_b['profile_id']}",
        headers=admin_headers,
        json={"decision": "REJECT", "rejection_reason": "Too short"},
    )
    assert short_reason.status_code == 422

    # Admin approves shelter A via PATCH /admin/verifications/{shelter_id}
    approve_res = client.patch(
        f"/api/v1/admin/verifications/{shelter_a['profile_id']}",
        headers=admin_headers,
        json={"decision": "APPROVE"},
    )
    assert approve_res.status_code == 200, approve_res.text
    approved = approve_res.json()
    assert approved["verification_status"] == "VERIFIED"
    assert approved["verified_by"] == admin_credentials["user_id"]
    assert approved["verified_at"] is not None
    assert approved["rejection_reason"] is None

    # Admin rejects shelter B and stores rejection reason
    reason_text = "Registration document number could not be validated."
    reject_res = client.patch(
        f"/api/v1/admin/verifications/{shelter_b['profile_id']}",
        headers=admin_headers,
        json={"decision": "REJECT", "rejection_reason": reason_text},
    )
    assert reject_res.status_code == 200
    rejected = reject_res.json()
    assert rejected["verification_status"] == "REJECTED"
    assert rejected["rejection_reason"] == reason_text
    assert rejected["verified_by"] == admin_credentials["user_id"]
    assert rejected["verified_at"] is None

    # Re-decision fails with 409 ALREADY_DECIDED
    redecide = client.post(
        f"/api/v1/admin/shelters/{shelter_a['profile_id']}/verify",
        headers=admin_headers,
        json={"decision": "REJECT", "rejection_reason": reason_text},
    )
    assert redecide.status_code == 409
    assert redecide.json()["error"]["code"] == "ALREADY_DECIDED"

    # Unknown shelter fails with 404
    missing = client.patch(
        "/api/v1/admin/verifications/shl_nonexistent",
        headers=admin_headers,
        json={"decision": "APPROVE"},
    )
    assert missing.status_code == 404

    # Verified shelters list returns only VERIFIED shelters; donor gets public summary
    verified_list = client.get("/api/v1/shelters", headers=donor_headers)
    assert verified_list.status_code == 200
    items = verified_list.json()
    assert len(items) == 1
    assert items[0]["shelter_id"] == shelter_a["profile_id"]
    assert "registration_number" not in items[0]
    assert "contact_phone" not in items[0]

    filtered_empty = client.get("/api/v1/shelters?city=Jaipur", headers=donor_headers)
    assert filtered_empty.status_code == 200
    assert filtered_empty.json() == []

    # Admin verifies donor via architecture route POST /admin/donors/{donor_id}/verify
    donor_verify = client.post(
        f"/api/v1/admin/donors/{donor_reg['profile_id']}/verify",
        headers=admin_headers,
        json={"decision": "APPROVE"},
    )
    assert donor_verify.status_code == 200
    assert donor_verify.json()["verification_status"] == "VERIFIED"

    # Pending queue is now empty
    final_pending = client.get("/api/v1/admin/verifications/pending", headers=admin_headers)
    assert final_pending.status_code == 200
    assert final_pending.json()["total_pending"] == 0

    # Urgency filter returns verified shelter with default LOW urgency
    urgency_list = client.get("/api/v1/shelters?urgency=LOW", headers=donor_headers)
    assert urgency_list.status_code == 200
    assert len(urgency_list.json()) == 1
    assert urgency_list.json()[0]["shelter_id"] == shelter_a["profile_id"]


def test_direct_donor_and_shelter_profile_endpoints(
    client: TestClient,
    donor_payload: dict,
    shelter_payload: dict,
):
    _, _, donor_headers = register_and_login(client, donor_payload)
    _, _, shelter_headers = register_and_login(client, shelter_payload)

    donor_me = client.get("/api/v1/donors/profile/me", headers=donor_headers)
    assert donor_me.status_code == 200
    donor_patch = client.patch(
        "/api/v1/donors/profile/me",
        headers=donor_headers,
        json={"city": "Noida"},
    )
    assert donor_patch.status_code == 200
    assert donor_patch.json()["city"] == "Noida"
    assert donor_patch.json()["verification_status"] == "PENDING"

    shelter_me = client.get("/api/v1/shelters/profile/me", headers=shelter_headers)
    assert shelter_me.status_code == 200
    shelter_patch = client.patch(
        "/api/v1/shelters/profile/me",
        headers=shelter_headers,
        json={"capacity_beds": 150},
    )
    assert shelter_patch.status_code == 200
    assert shelter_patch.json()["capacity_beds"] == 150
    assert shelter_patch.json()["verification_status"] == "PENDING"

    # Creating a second profile returns 409 PROFILE_ALREADY_EXISTS
    dup_donor = client.post(
        "/api/v1/donors/profile",
        headers=donor_headers,
        json=donor_payload["donor_profile"],
    )
    assert dup_donor.status_code == 409
    assert dup_donor.json()["error"]["code"] == "PROFILE_ALREADY_EXISTS"

    dup_shelter = client.post(
        "/api/v1/shelters/profile",
        headers=shelter_headers,
        json=shelter_payload["shelter_profile"],
    )
    assert dup_shelter.status_code == 409
    assert dup_shelter.json()["error"]["code"] == "PROFILE_ALREADY_EXISTS"


def test_cross_module_verification_contracts_and_dependencies(
    fake_db,
    donor_payload: dict,
    shelter_payload: dict,
    admin_credentials: dict,
):
    app = create_app()
    app.dependency_overrides[get_database] = lambda: fake_db

    @app.get("/_test/verified-shelter-only")
    def _shelter_only(summary=Depends(require_verified_shelter)):
        return {"shelter_id": summary.shelter_id}

    @app.get("/_test/verified-donor-only")
    def _donor_only(summary=Depends(require_verified_donor)):
        return {"donor_id": summary.donor_id}

    with TestClient(app) as tc:
        donor, _, donor_headers = register_and_login(tc, donor_payload)
        shelter, _, shelter_headers = register_and_login(tc, shelter_payload)

        # Pending shelter and donor blocked by verification guards
        s_guard = tc.get("/_test/verified-shelter-only", headers=shelter_headers)
        assert s_guard.status_code == 403
        assert s_guard.json()["error"]["code"] == "SHELTER_NOT_VERIFIED"

        d_guard = tc.get("/_test/verified-donor-only", headers=donor_headers)
        assert d_guard.status_code == 403
        assert d_guard.json()["error"]["code"] == "DONOR_NOT_VERIFIED"

        # Service contract checks
        service = IdentityService(IdentityRepository(fake_db))
        with pytest.raises(ShelterNotVerifiedError):
            service.get_shelter_verified_or_raise(shelter["profile_id"])
        with pytest.raises(DonorNotVerifiedError):
            service.get_donor_verified_or_raise(donor["profile_id"])
        with pytest.raises(NotFoundError):
            service.get_shelter_verified_or_raise("shl_missing")
        assert service.get_all_verified_shelters() == []

        # Disabling require_donor_verification policy allows pending donor
        fake_db[SYSTEM_SETTINGS_COLLECTION].insert_one(
            {"_id": POLICY_CONFIG_ID, "require_donor_verification": False}
        )
        assert tc.get("/_test/verified-donor-only", headers=donor_headers).status_code == 200

        # Approving shelter enables guard and get_all_verified_shelters
        assert (
            tc.patch(
                f"/api/v1/admin/verifications/{shelter['profile_id']}",
                headers=admin_credentials["headers"],
                json={"decision": "APPROVE"},
            ).status_code
            == 200
        )
        assert tc.get("/_test/verified-shelter-only", headers=shelter_headers).status_code == 200
        verified_locations = service.get_all_verified_shelters()
        assert len(verified_locations) == 1
        assert verified_locations[0].shelter_id == shelter["profile_id"]
        assert verified_locations[0].latitude == shelter_payload["shelter_profile"]["latitude"]
