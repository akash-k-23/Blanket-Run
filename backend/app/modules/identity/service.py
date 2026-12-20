from typing import Any

import jwt

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.modules.identity.constants import (
    DONOR_ID_PREFIX,
    PROFILE_REQUIRED_STATUS,
    PUBLIC_REGISTRATION_ROLES,
    SHELTER_ID_PREFIX,
    USER_ID_PREFIX,
    UserRole,
    VerificationDecision,
    VerificationStatus,
    default_weather_state,
    utc_now,
)
from app.modules.identity.errors import (
    ConflictError,
    DonorNotVerifiedError,
    ForbiddenError,
    NotFoundError,
    ShelterNotVerifiedError,
    UnauthorizedError,
)
from app.modules.identity.repository import (
    DuplicateKeyError,
    IdentityRepository,
    generate_prefixed_id,
)
from app.modules.identity.schemas import (
    AuthResponse,
    CurrentUser,
    DonorProfileResponse,
    DonorProfileUpdateRequest,
    DonorRegistration,
    DonorSummary,
    DonorVerificationResponse,
    IdentityProfileResponse,
    IdentityProfileUpdateRequest,
    LoginRequest,
    PendingVerificationsResponse,
    RegisterRequest,
    RegisterResponse,
    ShelterLocation,
    ShelterProfileResponse,
    ShelterProfileUpdateRequest,
    ShelterPublicSummary,
    ShelterRegistration,
    ShelterSummary,
    ShelterVerificationResponse,
    UserMeResponse,
    UserResponse,
    VerificationDecisionRequest,
    WeatherStateResponse,
)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _to_donor_response(doc: dict[str, Any]) -> DonorProfileResponse:
    return DonorProfileResponse(
        id=doc["_id"],
        donor_id=doc["_id"],
        user_id=doc["user_id"],
        display_name=doc["display_name"],
        donor_type=doc["donor_type"],
        organization_reg_no=doc.get("organization_reg_no"),
        contact_phone=doc["contact_phone"],
        city=doc["city"],
        verification_status=doc["verification_status"],
        verified_by=doc.get("verified_by"),
        verified_at=doc.get("verified_at"),
        rejection_reason=doc.get("rejection_reason"),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _to_weather_state(raw: dict[str, Any] | None) -> WeatherStateResponse:
    state = raw or default_weather_state()
    return WeatherStateResponse(**state)


def _to_shelter_response(doc: dict[str, Any]) -> ShelterProfileResponse:
    return ShelterProfileResponse(
        id=doc["_id"],
        shelter_id=doc["_id"],
        user_id=doc["user_id"],
        organization_name=doc["organization_name"],
        registration_number=doc["registration_number"],
        contact_name=doc["contact_name"],
        contact_phone=doc["contact_phone"],
        address_text=doc["address_text"],
        city=doc["city"],
        state=doc["state"],
        postal_code=doc["postal_code"],
        latitude=doc["latitude"],
        longitude=doc["longitude"],
        capacity_beds=doc.get("capacity_beds"),
        verification_status=doc["verification_status"],
        verified_by=doc.get("verified_by"),
        verified_at=doc.get("verified_at"),
        rejection_reason=doc.get("rejection_reason"),
        weather_state=_to_weather_state(doc.get("weather_state")),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def _to_shelter_public_summary(doc: dict[str, Any]) -> ShelterPublicSummary:
    return ShelterPublicSummary(
        id=doc["_id"],
        shelter_id=doc["_id"],
        organization_name=doc["organization_name"],
        city=doc["city"],
        state=doc["state"],
        postal_code=doc["postal_code"],
        capacity_beds=doc.get("capacity_beds"),
        verification_status=doc["verification_status"],
        weather_state=_to_weather_state(doc.get("weather_state")),
    )


def _to_user_me_response(
    user_doc: dict[str, Any],
    verification_status: str,
) -> UserMeResponse:
    return UserMeResponse(
        id=user_doc["_id"],
        user_id=user_doc["_id"],
        full_name=user_doc["full_name"],
        email=user_doc["email"],
        phone=user_doc.get("phone"),
        role=user_doc["role"],
        profile_id=user_doc.get("profile_id"),
        verification_status=verification_status,
        is_active=user_doc["is_active"],
        last_login_at=user_doc.get("last_login_at"),
        created_at=user_doc["created_at"],
        updated_at=user_doc["updated_at"],
    )


class IdentityService:
    """Business logic for authentication, RBAC, profiles, and admin verification."""

    def __init__(self, repository: IdentityRepository) -> None:
        self._repo = repository

    def _resolve_verification_status(self, user_doc: dict[str, Any]) -> str:
        role = user_doc["role"]
        profile_id = user_doc.get("profile_id")

        if role == UserRole.ADMIN.value:
            return VerificationStatus.VERIFIED.value

        if not profile_id:
            return PROFILE_REQUIRED_STATUS

        if role == UserRole.DONOR.value:
            profile = self._repo.get_donor_by_id(profile_id)
        elif role == UserRole.SHELTER.value:
            profile = self._repo.get_shelter_by_id(profile_id)
        else:
            return PROFILE_REQUIRED_STATUS

        if profile is None:
            return PROFILE_REQUIRED_STATUS

        return profile["verification_status"]

    def _assert_admin(self, actor: CurrentUser) -> None:
        if actor.role != UserRole.ADMIN.value:
            raise ForbiddenError("Administrator access is required for this action.")

    # --- Registration & Authentication ---

    def register(self, payload: RegisterRequest) -> RegisterResponse:
        if payload.role not in {r.value for r in PUBLIC_REGISTRATION_ROLES}:
            raise ForbiddenError(
                "Self-registration is permitted only for DONOR and SHELTER roles."
            )

        email = _normalize_email(str(payload.email))
        if self._repo.get_user_by_email(email) is not None:
            raise ConflictError(
                message="An account with this email already exists.",
                code="EMAIL_ALREADY_EXISTS",
                details={"email": email},
            )

        now = utc_now()
        user_id = generate_prefixed_id(USER_ID_PREFIX)
        profile_prefix = (
            DONOR_ID_PREFIX if payload.role == UserRole.DONOR.value else SHELTER_ID_PREFIX
        )
        profile_id = generate_prefixed_id(profile_prefix)

        user_doc = {
            "_id": user_id,
            "email": email,
            "password_hash": hash_password(payload.password),
            "full_name": payload.full_name.strip(),
            "phone": payload.phone,
            "role": payload.role,
            "profile_id": profile_id,
            "is_active": True,
            "last_login_at": None,
            "created_at": now,
            "updated_at": now,
        }

        try:
            created_user = self._repo.create_user(user_doc)
        except DuplicateKeyError as exc:
            raise ConflictError(
                message="An account with this email already exists.",
                code="EMAIL_ALREADY_EXISTS",
                details={"email": email},
            ) from exc

        donor_response: DonorProfileResponse | None = None
        shelter_response: ShelterProfileResponse | None = None

        try:
            if payload.role == UserRole.DONOR.value:
                assert payload.donor_profile is not None
                donor_doc = {
                    "_id": profile_id,
                    "user_id": user_id,
                    "display_name": payload.donor_profile.display_name.strip(),
                    "donor_type": payload.donor_profile.donor_type,
                    "organization_reg_no": payload.donor_profile.organization_reg_no,
                    "contact_phone": payload.donor_profile.contact_phone,
                    "city": payload.donor_profile.city.strip(),
                    "verification_status": VerificationStatus.PENDING.value,
                    "verified_by": None,
                    "verified_at": None,
                    "rejection_reason": None,
                    "created_at": now,
                    "updated_at": now,
                }
                created_donor = self._repo.create_donor(donor_doc)
                donor_response = _to_donor_response(created_donor)
            else:
                assert payload.shelter_profile is not None
                shelter_doc = {
                    "_id": profile_id,
                    "user_id": user_id,
                    "organization_name": payload.shelter_profile.organization_name.strip(),
                    "registration_number": payload.shelter_profile.registration_number.strip(),
                    "contact_name": payload.shelter_profile.contact_name.strip(),
                    "contact_phone": payload.shelter_profile.contact_phone,
                    "address_text": payload.shelter_profile.address_text.strip(),
                    "city": payload.shelter_profile.city.strip(),
                    "state": payload.shelter_profile.state.strip(),
                    "postal_code": payload.shelter_profile.postal_code.strip(),
                    "latitude": payload.shelter_profile.latitude,
                    "longitude": payload.shelter_profile.longitude,
                    "capacity_beds": payload.shelter_profile.capacity_beds,
                    "verification_status": VerificationStatus.PENDING.value,
                    "verified_by": None,
                    "verified_at": None,
                    "rejection_reason": None,
                    "weather_state": default_weather_state(),
                    "created_at": now,
                    "updated_at": now,
                }
                created_shelter = self._repo.create_shelter(shelter_doc)
                shelter_response = _to_shelter_response(created_shelter)
        except Exception:
            self._repo.delete_user_by_id(user_id)
            raise

        return RegisterResponse(
            id=created_user["_id"],
            user_id=created_user["_id"],
            full_name=created_user["full_name"],
            email=created_user["email"],
            phone=created_user.get("phone"),
            role=created_user["role"],
            profile_id=profile_id,
            verification_status=VerificationStatus.PENDING.value,
            is_active=created_user["is_active"],
            donor_profile=donor_response,
            shelter_profile=shelter_response,
        )

    def login(self, payload: LoginRequest) -> AuthResponse:
        email = _normalize_email(str(payload.email))
        user_doc = self._repo.get_user_by_email(email)

        if user_doc is None or not verify_password(
            payload.password, user_doc["password_hash"]
        ):
            raise UnauthorizedError(
                message="Invalid email or password.",
                code="INVALID_CREDENTIALS",
            )

        if not user_doc.get("is_active", False):
            raise ForbiddenError(
                message="This account has been deactivated.",
                code="USER_INACTIVE",
            )

        now = utc_now()
        self._repo.update_user_last_login(user_doc["_id"], now)

        settings = get_settings()
        access_token = create_access_token(
            user_id=user_doc["_id"],
            role=user_doc["role"],
        )

        return AuthResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in_seconds=settings.access_token_expire_minutes * 60,
            user=UserResponse(
                id=user_doc["_id"],
                full_name=user_doc["full_name"],
                email=user_doc["email"],
                role=user_doc["role"],
                profile_id=user_doc.get("profile_id"),
                is_active=user_doc["is_active"],
            ),
        )

    def authenticate_token(self, token: str) -> CurrentUser:
        try:
            payload = decode_access_token(token)
        except jwt.ExpiredSignatureError as exc:
            raise UnauthorizedError(
                message="Access token has expired.",
                code="TOKEN_EXPIRED",
            ) from exc
        except jwt.InvalidTokenError as exc:
            raise UnauthorizedError(
                message="Invalid authentication token.",
                code="UNAUTHORIZED",
            ) from exc

        user_id = payload.get("sub")
        token_role = payload.get("role")
        if not user_id or not isinstance(user_id, str) or not token_role:
            raise UnauthorizedError(
                message="Invalid authentication token payload.",
                code="UNAUTHORIZED",
            )

        user_doc = self._repo.get_user_by_id(user_id)
        if user_doc is None:
            raise UnauthorizedError(
                message="Authenticated user no longer exists.",
                code="UNAUTHORIZED",
            )

        if not user_doc.get("is_active", False):
            raise ForbiddenError(
                message="This account has been deactivated.",
                code="USER_INACTIVE",
            )

        verification_status = self._resolve_verification_status(user_doc)
        return CurrentUser(
            user_id=user_doc["_id"],
            email=user_doc["email"],
            full_name=user_doc["full_name"],
            phone=user_doc.get("phone"),
            role=user_doc["role"],
            profile_id=user_doc.get("profile_id"),
            verification_status=verification_status,
            is_active=user_doc["is_active"],
        )

    def get_me(self, current_user: CurrentUser) -> UserMeResponse:
        user_doc = self._repo.get_user_by_id(current_user.user_id)
        if user_doc is None:
            raise NotFoundError("User account not found.")
        verification_status = self._resolve_verification_status(user_doc)
        return _to_user_me_response(user_doc, verification_status)

    # --- Unified Identity Profile (/api/v1/identity/profile) ---

    def get_identity_profile(self, current_user: CurrentUser) -> IdentityProfileResponse:
        user_doc = self._repo.get_user_by_id(current_user.user_id)
        if user_doc is None:
            raise NotFoundError("User account not found.")

        donor_response: DonorProfileResponse | None = None
        shelter_response: ShelterProfileResponse | None = None

        if user_doc["role"] == UserRole.DONOR.value:
            donor_doc = self._repo.get_donor_by_user_id(user_doc["_id"])
            if donor_doc is not None:
                donor_response = _to_donor_response(donor_doc)
        elif user_doc["role"] == UserRole.SHELTER.value:
            shelter_doc = self._repo.get_shelter_by_user_id(user_doc["_id"])
            if shelter_doc is not None:
                shelter_response = _to_shelter_response(shelter_doc)

        verification_status = self._resolve_verification_status(user_doc)
        return IdentityProfileResponse(
            user=_to_user_me_response(user_doc, verification_status),
            donor_profile=donor_response,
            shelter_profile=shelter_response,
        )

    def update_identity_profile(
        self,
        current_user: CurrentUser,
        payload: IdentityProfileUpdateRequest,
    ) -> IdentityProfileResponse:
        if payload.donor_profile is not None and current_user.role != UserRole.DONOR.value:
            raise ForbiddenError("Only donor accounts can update a donor profile.")
        if (
            payload.shelter_profile is not None
            and current_user.role != UserRole.SHELTER.value
        ):
            raise ForbiddenError("Only shelter accounts can update a shelter profile.")

        now = utc_now()
        user_updates = payload.model_dump(
            include={"full_name", "phone"},
            exclude_unset=True,
        )
        if "full_name" in user_updates and user_updates["full_name"] is not None:
            user_updates["full_name"] = user_updates["full_name"].strip()

        if user_updates:
            updated_user = self._repo.update_user_fields(
                current_user.user_id, user_updates, now
            )
            if updated_user is None:
                raise NotFoundError("User account not found.")

        if payload.donor_profile is not None:
            donor_updates = payload.donor_profile.model_dump(exclude_unset=True)
            if donor_updates:
                self._apply_donor_profile_update(current_user, donor_updates, now)

        if payload.shelter_profile is not None:
            shelter_updates = payload.shelter_profile.model_dump(exclude_unset=True)
            if shelter_updates:
                self._apply_shelter_profile_update(current_user, shelter_updates, now)

        return self.get_identity_profile(current_user)

    # --- Donor Profile Management ---

    def create_donor_profile(
        self,
        current_user: CurrentUser,
        payload: DonorRegistration,
    ) -> DonorProfileResponse:
        if current_user.role != UserRole.DONOR.value:
            raise ForbiddenError("Only donor accounts can create a donor profile.")
        if self._repo.get_donor_by_user_id(current_user.user_id) is not None:
            raise ConflictError(
                message="Donor profile already exists for this account.",
                code="PROFILE_ALREADY_EXISTS",
            )

        now = utc_now()
        donor_id = generate_prefixed_id(DONOR_ID_PREFIX)
        donor_doc = {
            "_id": donor_id,
            "user_id": current_user.user_id,
            "display_name": payload.display_name.strip(),
            "donor_type": payload.donor_type,
            "organization_reg_no": payload.organization_reg_no,
            "contact_phone": payload.contact_phone,
            "city": payload.city.strip(),
            "verification_status": VerificationStatus.PENDING.value,
            "verified_by": None,
            "verified_at": None,
            "rejection_reason": None,
            "created_at": now,
            "updated_at": now,
        }
        try:
            created = self._repo.create_donor(donor_doc)
        except DuplicateKeyError as exc:
            raise ConflictError(
                message="Donor profile already exists for this account.",
                code="PROFILE_ALREADY_EXISTS",
            ) from exc

        self._repo.update_user_fields(
            current_user.user_id, {"profile_id": donor_id}, now
        )
        return _to_donor_response(created)

    def get_own_donor_profile(self, current_user: CurrentUser) -> DonorProfileResponse:
        if current_user.role != UserRole.DONOR.value:
            raise ForbiddenError("Only donor accounts can access this endpoint.")
        donor_doc = self._repo.get_donor_by_user_id(current_user.user_id)
        if donor_doc is None:
            raise NotFoundError("Donor profile not found.")
        return _to_donor_response(donor_doc)

    def _apply_donor_profile_update(
        self,
        current_user: CurrentUser,
        updates: dict[str, Any],
        now: Any,
    ) -> dict[str, Any]:
        existing = self._repo.get_donor_by_user_id(current_user.user_id)
        if existing is None:
            raise NotFoundError("Donor profile not found.")

        updated = self._repo.update_donor_fields(
            existing["_id"],
            current_user.user_id,
            updates,
            now,
        )
        if updated is None:
            raise NotFoundError("Donor profile not found.")
        return updated

    def update_own_donor_profile(
        self,
        current_user: CurrentUser,
        payload: DonorProfileUpdateRequest,
    ) -> DonorProfileResponse:
        if current_user.role != UserRole.DONOR.value:
            raise ForbiddenError("Only donor accounts can update a donor profile.")
        updates = payload.model_dump(exclude_unset=True)
        updated = self._apply_donor_profile_update(current_user, updates, utc_now())
        return _to_donor_response(updated)

    def get_donor_by_id(
        self,
        donor_id: str,
        current_user: CurrentUser,
    ) -> DonorProfileResponse:
        donor_doc = self._repo.get_donor_by_id(donor_id)
        if donor_doc is None:
            raise NotFoundError("Donor profile not found.")

        if (
            current_user.role != UserRole.ADMIN.value
            and donor_doc["user_id"] != current_user.user_id
        ):
            raise ForbiddenError("You can only view your own donor profile.")

        return _to_donor_response(donor_doc)

    # --- Shelter Profile Management ---

    def create_shelter_profile(
        self,
        current_user: CurrentUser,
        payload: ShelterRegistration,
    ) -> ShelterProfileResponse:
        if current_user.role != UserRole.SHELTER.value:
            raise ForbiddenError("Only shelter accounts can create a shelter profile.")
        if self._repo.get_shelter_by_user_id(current_user.user_id) is not None:
            raise ConflictError(
                message="Shelter profile already exists for this account.",
                code="PROFILE_ALREADY_EXISTS",
            )

        now = utc_now()
        shelter_id = generate_prefixed_id(SHELTER_ID_PREFIX)
        shelter_doc = {
            "_id": shelter_id,
            "user_id": current_user.user_id,
            "organization_name": payload.organization_name.strip(),
            "registration_number": payload.registration_number.strip(),
            "contact_name": payload.contact_name.strip(),
            "contact_phone": payload.contact_phone,
            "address_text": payload.address_text.strip(),
            "city": payload.city.strip(),
            "state": payload.state.strip(),
            "postal_code": payload.postal_code.strip(),
            "latitude": payload.latitude,
            "longitude": payload.longitude,
            "capacity_beds": payload.capacity_beds,
            "verification_status": VerificationStatus.PENDING.value,
            "verified_by": None,
            "verified_at": None,
            "rejection_reason": None,
            "weather_state": default_weather_state(),
            "created_at": now,
            "updated_at": now,
        }
        try:
            created = self._repo.create_shelter(shelter_doc)
        except DuplicateKeyError as exc:
            raise ConflictError(
                message="Shelter profile already exists for this account.",
                code="PROFILE_ALREADY_EXISTS",
            ) from exc

        self._repo.update_user_fields(
            current_user.user_id, {"profile_id": shelter_id}, now
        )
        return _to_shelter_response(created)

    def get_own_shelter_profile(
        self,
        current_user: CurrentUser,
    ) -> ShelterProfileResponse:
        if current_user.role != UserRole.SHELTER.value:
            raise ForbiddenError("Only shelter accounts can access this endpoint.")
        shelter_doc = self._repo.get_shelter_by_user_id(current_user.user_id)
        if shelter_doc is None:
            raise NotFoundError("Shelter profile not found.")
        return _to_shelter_response(shelter_doc)

    def _apply_shelter_profile_update(
        self,
        current_user: CurrentUser,
        updates: dict[str, Any],
        now: Any,
    ) -> dict[str, Any]:
        existing = self._repo.get_shelter_by_user_id(current_user.user_id)
        if existing is None:
            raise NotFoundError("Shelter profile not found.")

        updated = self._repo.update_shelter_fields(
            existing["_id"],
            current_user.user_id,
            updates,
            now,
        )
        if updated is None:
            raise NotFoundError("Shelter profile not found.")
        return updated

    def update_own_shelter_profile(
        self,
        current_user: CurrentUser,
        payload: ShelterProfileUpdateRequest,
    ) -> ShelterProfileResponse:
        if current_user.role != UserRole.SHELTER.value:
            raise ForbiddenError("Only shelter accounts can update a shelter profile.")
        updates = payload.model_dump(exclude_unset=True)
        updated = self._apply_shelter_profile_update(current_user, updates, utc_now())
        return _to_shelter_response(updated)

    def list_verified_shelters(
        self,
        *,
        city: str | None = None,
        urgency: str | None = None,
    ) -> list[ShelterPublicSummary]:
        docs = self._repo.list_verified_shelters(city=city, urgency=urgency)
        return [_to_shelter_public_summary(doc) for doc in docs]

    def get_shelter_detail(
        self,
        shelter_id: str,
        current_user: CurrentUser,
    ) -> ShelterProfileResponse | ShelterPublicSummary:
        shelter_doc = self._repo.get_shelter_by_id(shelter_id)
        if shelter_doc is None:
            raise NotFoundError("Shelter profile not found.")

        is_admin = current_user.role == UserRole.ADMIN.value
        is_owner = shelter_doc["user_id"] == current_user.user_id

        if is_admin or is_owner:
            return _to_shelter_response(shelter_doc)

        if shelter_doc["verification_status"] != VerificationStatus.VERIFIED.value:
            raise ForbiddenError(
                message="Unverified shelter details are restricted to the owner and administrators.",
                code="FORBIDDEN",
            )

        return _to_shelter_public_summary(shelter_doc)

    # --- Admin Verification ---

    def list_pending_verifications(
        self,
        admin_user: CurrentUser,
    ) -> PendingVerificationsResponse:
        self._assert_admin(admin_user)
        shelters = [
            _to_shelter_response(doc)
            for doc in self._repo.list_shelters_by_status(VerificationStatus.PENDING.value)
        ]
        donors = [
            _to_donor_response(doc)
            for doc in self._repo.list_donors_by_status(VerificationStatus.PENDING.value)
        ]
        return PendingVerificationsResponse(
            shelters=shelters,
            donors=donors,
            total_pending=len(shelters) + len(donors),
        )

    def verify_shelter(
        self,
        shelter_id: str,
        admin_user: CurrentUser,
        payload: VerificationDecisionRequest,
    ) -> ShelterVerificationResponse:
        self._assert_admin(admin_user)

        existing = self._repo.get_shelter_by_id(shelter_id)
        if existing is None:
            raise NotFoundError(
                message="Shelter not found.",
                code="NOT_FOUND",
                details={"shelter_id": shelter_id},
            )

        if existing["verification_status"] != VerificationStatus.PENDING.value:
            raise ConflictError(
                message="Verification decision has already been recorded for this shelter.",
                code="ALREADY_DECIDED",
                details={
                    "shelter_id": shelter_id,
                    "current_status": existing["verification_status"],
                },
            )

        now = utc_now()
        if payload.decision == VerificationDecision.APPROVE.value:
            new_status = VerificationStatus.VERIFIED.value
            verified_at = now
            rejection_reason = None
        else:
            new_status = VerificationStatus.REJECTED.value
            verified_at = None
            rejection_reason = payload.rejection_reason

        updated = self._repo.set_shelter_verification_decision(
            shelter_id,
            new_status=new_status,
            admin_user_id=admin_user.user_id,
            verified_at=verified_at,
            rejection_reason=rejection_reason,
            now=now,
        )
        if updated is None:
            raise ConflictError(
                message="Verification decision has already been recorded for this shelter.",
                code="ALREADY_DECIDED",
                details={"shelter_id": shelter_id},
            )

        return ShelterVerificationResponse(
            shelter_id=updated["_id"],
            verification_status=updated["verification_status"],
            verified_by=updated.get("verified_by"),
            verified_at=updated.get("verified_at"),
            rejection_reason=updated.get("rejection_reason"),
        )

    def verify_donor(
        self,
        donor_id: str,
        admin_user: CurrentUser,
        payload: VerificationDecisionRequest,
    ) -> DonorVerificationResponse:
        self._assert_admin(admin_user)

        existing = self._repo.get_donor_by_id(donor_id)
        if existing is None:
            raise NotFoundError(
                message="Donor not found.",
                code="NOT_FOUND",
                details={"donor_id": donor_id},
            )

        if existing["verification_status"] != VerificationStatus.PENDING.value:
            raise ConflictError(
                message="Verification decision has already been recorded for this donor.",
                code="ALREADY_DECIDED",
                details={
                    "donor_id": donor_id,
                    "current_status": existing["verification_status"],
                },
            )

        now = utc_now()
        if payload.decision == VerificationDecision.APPROVE.value:
            new_status = VerificationStatus.VERIFIED.value
            verified_at = now
            rejection_reason = None
        else:
            new_status = VerificationStatus.REJECTED.value
            verified_at = None
            rejection_reason = payload.rejection_reason

        updated = self._repo.set_donor_verification_decision(
            donor_id,
            new_status=new_status,
            admin_user_id=admin_user.user_id,
            verified_at=verified_at,
            rejection_reason=rejection_reason,
            now=now,
        )
        if updated is None:
            raise ConflictError(
                message="Verification decision has already been recorded for this donor.",
                code="ALREADY_DECIDED",
                details={"donor_id": donor_id},
            )

        return DonorVerificationResponse(
            donor_id=updated["_id"],
            verification_status=updated["verification_status"],
            verified_by=updated.get("verified_by"),
            verified_at=updated.get("verified_at"),
            rejection_reason=updated.get("rejection_reason"),
        )

    # --- Cross-Module Provider Contracts (consumed by M2, M3, M4) ---

    def get_shelter_verified_or_raise(self, shelter_id: str) -> ShelterSummary:
        doc = self._repo.get_shelter_by_id(shelter_id)
        if doc is None:
            raise NotFoundError(
                message="Shelter not found.",
                code="NOT_FOUND",
                details={"shelter_id": shelter_id},
            )

        if doc["verification_status"] != VerificationStatus.VERIFIED.value:
            raise ShelterNotVerifiedError(
                shelter_id=doc["_id"],
                verification_status=doc["verification_status"],
            )

        weather_state = doc.get("weather_state") or {}
        return ShelterSummary(
            shelter_id=doc["_id"],
            user_id=doc["user_id"],
            organization_name=doc["organization_name"],
            city=doc["city"],
            state=doc["state"],
            latitude=doc["latitude"],
            longitude=doc["longitude"],
            verification_status=doc["verification_status"],
            current_weather_urgency=weather_state.get("current_weather_urgency", "LOW"),
        )

    def get_donor_verified_or_raise(self, donor_id: str) -> DonorSummary:
        doc = self._repo.get_donor_by_id(donor_id)
        if doc is None:
            raise NotFoundError(
                message="Donor not found.",
                code="NOT_FOUND",
                details={"donor_id": donor_id},
            )

        require_verification = self._repo.get_require_donor_verification()
        if (
            require_verification
            and doc["verification_status"] != VerificationStatus.VERIFIED.value
        ):
            raise DonorNotVerifiedError(
                donor_id=doc["_id"],
                verification_status=doc["verification_status"],
            )

        return DonorSummary(
            donor_id=doc["_id"],
            user_id=doc["user_id"],
            display_name=doc["display_name"],
            donor_type=doc["donor_type"],
            city=doc["city"],
            verification_status=doc["verification_status"],
        )

    def get_all_verified_shelters(self) -> list[ShelterLocation]:
        docs = self._repo.list_verified_shelters()
        return [
            ShelterLocation(
                shelter_id=doc["_id"],
                organization_name=doc["organization_name"],
                city=doc["city"],
                state=doc["state"],
                latitude=doc["latitude"],
                longitude=doc["longitude"],
                current_weather_urgency=(doc.get("weather_state") or {}).get(
                    "current_weather_urgency", "LOW"
                ),
            )
            for doc in docs
        ]
