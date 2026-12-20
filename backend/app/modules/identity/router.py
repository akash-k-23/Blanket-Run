from fastapi import APIRouter, Depends, Query, status

from app.modules.identity.constants import UrgencyLevel, UserRole
from app.modules.identity.dependencies import (
    get_current_user,
    get_identity_service,
    require_role,
)
from app.modules.identity.schemas import (
    AuthResponse,
    CurrentUser,
    DonorProfileResponse,
    DonorProfileUpdateRequest,
    DonorRegistration,
    DonorVerificationResponse,
    IdentityProfileResponse,
    IdentityProfileUpdateRequest,
    LoginRequest,
    PendingVerificationsResponse,
    RegisterRequest,
    RegisterResponse,
    ShelterProfileResponse,
    ShelterProfileUpdateRequest,
    ShelterPublicSummary,
    ShelterRegistration,
    ShelterVerificationResponse,
    UserMeResponse,
    VerificationDecisionRequest,
)
from app.modules.identity.service import IdentityService

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
identity_router = APIRouter(prefix="/identity", tags=["Identity"])
donors_router = APIRouter(prefix="/donors", tags=["Donors"])
shelters_router = APIRouter(prefix="/shelters", tags=["Shelters"])
admin_verification_router = APIRouter(
    prefix="/admin",
    tags=["Admin Verification"],
)


# --- Authentication ---


@auth_router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    service: IdentityService = Depends(get_identity_service),
) -> RegisterResponse:
    return service.register(payload)


@auth_router.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
)
def login(
    payload: LoginRequest,
    service: IdentityService = Depends(get_identity_service),
) -> AuthResponse:
    return service.login(payload)


@auth_router.get(
    "/me",
    response_model=UserMeResponse,
    status_code=status.HTTP_200_OK,
)
def get_me(
    current_user: CurrentUser = Depends(get_current_user),
    service: IdentityService = Depends(get_identity_service),
) -> UserMeResponse:
    return service.get_me(current_user)


# --- Unified Identity Profile ---


@identity_router.get(
    "/profile",
    response_model=IdentityProfileResponse,
    status_code=status.HTTP_200_OK,
)
def get_identity_profile(
    current_user: CurrentUser = Depends(get_current_user),
    service: IdentityService = Depends(get_identity_service),
) -> IdentityProfileResponse:
    return service.get_identity_profile(current_user)


@identity_router.patch(
    "/profile",
    response_model=IdentityProfileResponse,
    status_code=status.HTTP_200_OK,
)
def update_identity_profile(
    payload: IdentityProfileUpdateRequest,
    current_user: CurrentUser = Depends(get_current_user),
    service: IdentityService = Depends(get_identity_service),
) -> IdentityProfileResponse:
    return service.update_identity_profile(current_user, payload)


# --- Donor Profiles (architecture/04_API_SPECIFICATION.md Section 3) ---


@donors_router.post(
    "/profile",
    response_model=DonorProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_donor_profile(
    payload: DonorRegistration,
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: IdentityService = Depends(get_identity_service),
) -> DonorProfileResponse:
    return service.create_donor_profile(current_user, payload)


@donors_router.get(
    "/profile/me",
    response_model=DonorProfileResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_donor_profile(
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: IdentityService = Depends(get_identity_service),
) -> DonorProfileResponse:
    return service.get_own_donor_profile(current_user)


@donors_router.patch(
    "/profile/me",
    response_model=DonorProfileResponse,
    status_code=status.HTTP_200_OK,
)
def update_my_donor_profile(
    payload: DonorProfileUpdateRequest,
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: IdentityService = Depends(get_identity_service),
) -> DonorProfileResponse:
    return service.update_own_donor_profile(current_user, payload)


@donors_router.get(
    "/{donor_id}",
    response_model=DonorProfileResponse,
    status_code=status.HTTP_200_OK,
)
def get_donor_by_id(
    donor_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    service: IdentityService = Depends(get_identity_service),
) -> DonorProfileResponse:
    return service.get_donor_by_id(donor_id, current_user)


# --- Shelter Profiles (architecture/04_API_SPECIFICATION.md Section 4) ---


@shelters_router.post(
    "/profile",
    response_model=ShelterProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_shelter_profile(
    payload: ShelterRegistration,
    current_user: CurrentUser = Depends(require_role(UserRole.SHELTER)),
    service: IdentityService = Depends(get_identity_service),
) -> ShelterProfileResponse:
    return service.create_shelter_profile(current_user, payload)


@shelters_router.get(
    "/profile/me",
    response_model=ShelterProfileResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_shelter_profile(
    current_user: CurrentUser = Depends(require_role(UserRole.SHELTER)),
    service: IdentityService = Depends(get_identity_service),
) -> ShelterProfileResponse:
    return service.get_own_shelter_profile(current_user)


@shelters_router.patch(
    "/profile/me",
    response_model=ShelterProfileResponse,
    status_code=status.HTTP_200_OK,
)
def update_my_shelter_profile(
    payload: ShelterProfileUpdateRequest,
    current_user: CurrentUser = Depends(require_role(UserRole.SHELTER)),
    service: IdentityService = Depends(get_identity_service),
) -> ShelterProfileResponse:
    return service.update_own_shelter_profile(current_user, payload)


@shelters_router.get(
    "",
    response_model=list[ShelterPublicSummary],
    status_code=status.HTTP_200_OK,
)
def list_verified_shelters(
    city: str | None = Query(default=None),
    urgency: UrgencyLevel | None = Query(default=None),
    _: CurrentUser = Depends(get_current_user),
    service: IdentityService = Depends(get_identity_service),
) -> list[ShelterPublicSummary]:
    return service.list_verified_shelters(
        city=city,
        urgency=urgency.value if urgency is not None else None,
    )


@shelters_router.get(
    "/{shelter_id}",
    response_model=ShelterProfileResponse | ShelterPublicSummary,
    status_code=status.HTTP_200_OK,
)
def get_shelter_detail(
    shelter_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    service: IdentityService = Depends(get_identity_service),
) -> ShelterProfileResponse | ShelterPublicSummary:
    return service.get_shelter_detail(shelter_id, current_user)


# --- Admin Verification ---


@admin_verification_router.get(
    "/verifications/pending",
    response_model=PendingVerificationsResponse,
    status_code=status.HTTP_200_OK,
)
def list_pending_verifications(
    admin_user: CurrentUser = Depends(require_role(UserRole.ADMIN)),
    service: IdentityService = Depends(get_identity_service),
) -> PendingVerificationsResponse:
    return service.list_pending_verifications(admin_user)


@admin_verification_router.patch(
    "/verifications/{shelter_id}",
    response_model=ShelterVerificationResponse,
    status_code=status.HTTP_200_OK,
)
def decide_shelter_verification(
    shelter_id: str,
    payload: VerificationDecisionRequest,
    admin_user: CurrentUser = Depends(require_role(UserRole.ADMIN)),
    service: IdentityService = Depends(get_identity_service),
) -> ShelterVerificationResponse:
    return service.verify_shelter(shelter_id, admin_user, payload)


@admin_verification_router.post(
    "/shelters/{shelter_id}/verify",
    response_model=ShelterVerificationResponse,
    status_code=status.HTTP_200_OK,
)
def verify_shelter(
    shelter_id: str,
    payload: VerificationDecisionRequest,
    admin_user: CurrentUser = Depends(require_role(UserRole.ADMIN)),
    service: IdentityService = Depends(get_identity_service),
) -> ShelterVerificationResponse:
    return service.verify_shelter(shelter_id, admin_user, payload)


@admin_verification_router.post(
    "/donors/{donor_id}/verify",
    response_model=DonorVerificationResponse,
    status_code=status.HTTP_200_OK,
)
def verify_donor(
    donor_id: str,
    payload: VerificationDecisionRequest,
    admin_user: CurrentUser = Depends(require_role(UserRole.ADMIN)),
    service: IdentityService = Depends(get_identity_service),
) -> DonorVerificationResponse:
    return service.verify_donor(donor_id, admin_user, payload)


router = APIRouter()
router.include_router(auth_router)
router.include_router(identity_router)
router.include_router(donors_router)
router.include_router(shelters_router)
router.include_router(admin_verification_router)
