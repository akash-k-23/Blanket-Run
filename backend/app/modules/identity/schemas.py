from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.modules.identity.constants import MIN_REJECTION_REASON_LENGTH


class DonorRegistration(BaseModel):
    display_name: str = Field(min_length=2, max_length=150)
    donor_type: Literal["INDIVIDUAL", "ORGANIZATION"]
    contact_phone: str = Field(min_length=7, max_length=20)
    city: str = Field(min_length=2, max_length=80)
    organization_reg_no: str | None = None


class ShelterRegistration(BaseModel):
    organization_name: str = Field(min_length=3, max_length=150)
    registration_number: str
    contact_name: str = Field(min_length=2, max_length=100)
    contact_phone: str = Field(min_length=7, max_length=20)
    address_text: str
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    postal_code: str = Field(min_length=4, max_length=12)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    capacity_beds: int | None = Field(default=None, ge=0)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    phone: str | None = None
    role: Literal["DONOR", "SHELTER"]

    donor_profile: DonorRegistration | None = None
    shelter_profile: ShelterRegistration | None = None

    @model_validator(mode="after")
    def validate_profile(self):
        if self.role == "DONOR":
            if self.donor_profile is None or self.shelter_profile is not None:
                raise ValueError("Donor registration requires only donor_profile")

        if self.role == "SHELTER":
            if self.shelter_profile is None or self.donor_profile is not None:
                raise ValueError("Shelter registration requires only shelter_profile")

        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: EmailStr
    role: Literal["DONOR", "SHELTER", "ADMIN"]
    profile_id: str | None
    is_active: bool


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int | None = None
    user: UserResponse


class CurrentUser(BaseModel):
    """Authenticated caller context injected by JWT auth dependencies."""

    user_id: str
    email: EmailStr
    full_name: str
    phone: str | None = None
    role: Literal["DONOR", "SHELTER", "ADMIN"]
    profile_id: str | None = None
    verification_status: str
    is_active: bool = True


class WeatherStateResponse(BaseModel):
    current_weather_urgency: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"
    last_forecast_min_temp_c: float | None = None
    pending_lower_urgency: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] | None = None
    consecutive_lower_count: int = 0
    consecutive_failures: int = 0
    last_successful_at: datetime | None = None
    last_attempt_at: datetime | None = None
    last_error: str | None = None
    provider: str | None = None


class DonorProfileResponse(BaseModel):
    id: str
    donor_id: str
    user_id: str
    display_name: str
    donor_type: Literal["INDIVIDUAL", "ORGANIZATION"]
    organization_reg_no: str | None = None
    contact_phone: str
    city: str
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]
    verified_by: str | None = None
    verified_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class ShelterProfileResponse(BaseModel):
    id: str
    shelter_id: str
    user_id: str
    organization_name: str
    registration_number: str
    contact_name: str
    contact_phone: str
    address_text: str
    city: str
    state: str
    postal_code: str
    latitude: float
    longitude: float
    capacity_beds: int | None = None
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]
    verified_by: str | None = None
    verified_at: datetime | None = None
    rejection_reason: str | None = None
    weather_state: WeatherStateResponse
    created_at: datetime
    updated_at: datetime


class ShelterPublicSummary(BaseModel):
    id: str
    shelter_id: str
    organization_name: str
    city: str
    state: str
    postal_code: str
    capacity_beds: int | None = None
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]
    weather_state: WeatherStateResponse


class UserMeResponse(BaseModel):
    id: str
    user_id: str
    full_name: str
    email: EmailStr
    phone: str | None = None
    role: Literal["DONOR", "SHELTER", "ADMIN"]
    profile_id: str | None = None
    verification_status: str
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class RegisterResponse(BaseModel):
    id: str
    user_id: str
    full_name: str
    email: EmailStr
    phone: str | None = None
    role: Literal["DONOR", "SHELTER"]
    profile_id: str
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]
    is_active: bool
    donor_profile: DonorProfileResponse | None = None
    shelter_profile: ShelterProfileResponse | None = None


class DonorProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=150)
    donor_type: Literal["INDIVIDUAL", "ORGANIZATION"] | None = None
    organization_reg_no: str | None = None
    contact_phone: str | None = Field(default=None, min_length=7, max_length=20)
    city: str | None = Field(default=None, min_length=2, max_length=80)


class ShelterProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_name: str | None = Field(default=None, min_length=3, max_length=150)
    registration_number: str | None = Field(default=None, min_length=1)
    contact_name: str | None = Field(default=None, min_length=2, max_length=100)
    contact_phone: str | None = Field(default=None, min_length=7, max_length=20)
    address_text: str | None = Field(default=None, min_length=1)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    state: str | None = Field(default=None, min_length=2, max_length=80)
    postal_code: str | None = Field(default=None, min_length=4, max_length=12)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    capacity_beds: int | None = Field(default=None, ge=0)


class IdentityProfileResponse(BaseModel):
    user: UserMeResponse
    donor_profile: DonorProfileResponse | None = None
    shelter_profile: ShelterProfileResponse | None = None


class IdentityProfileUpdateRequest(BaseModel):
    """Permitted self-service profile updates.

    `extra="forbid"` ensures users cannot pass protected fields such as
    `role`, `verification_status`, `verified_by`, `is_active`, or `user_id`.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = None
    donor_profile: DonorProfileUpdateRequest | None = None
    shelter_profile: ShelterProfileUpdateRequest | None = None


class VerificationDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVE", "REJECT"]
    rejection_reason: str | None = None

    @model_validator(mode="after")
    def validate_rejection_reason(self):
        if self.decision == "REJECT":
            reason = (self.rejection_reason or "").strip()
            if len(reason) < MIN_REJECTION_REASON_LENGTH:
                raise ValueError(
                    f"rejection_reason must be at least {MIN_REJECTION_REASON_LENGTH} characters when rejecting."
                )
            self.rejection_reason = reason
        else:
            self.rejection_reason = None
        return self


class ShelterVerificationResponse(BaseModel):
    shelter_id: str
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]
    verified_by: str | None = None
    verified_at: datetime | None = None
    rejection_reason: str | None = None


class DonorVerificationResponse(BaseModel):
    donor_id: str
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]
    verified_by: str | None = None
    verified_at: datetime | None = None
    rejection_reason: str | None = None


class PendingVerificationsResponse(BaseModel):
    shelters: list[ShelterProfileResponse]
    donors: list[DonorProfileResponse]
    total_pending: int


# Cross-module service contract DTOs (architecture/02_SYSTEM_ARCHITECTURE.md Section 5.3)
class ShelterSummary(BaseModel):
    shelter_id: str
    user_id: str
    organization_name: str
    city: str
    state: str
    latitude: float
    longitude: float
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]
    current_weather_urgency: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"


class DonorSummary(BaseModel):
    donor_id: str
    user_id: str
    display_name: str
    donor_type: Literal["INDIVIDUAL", "ORGANIZATION"]
    city: str
    verification_status: Literal["PENDING", "VERIFIED", "REJECTED"]


class ShelterLocation(BaseModel):
    shelter_id: str
    organization_name: str
    city: str
    state: str
    latitude: float
    longitude: float
    current_weather_urgency: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "LOW"

