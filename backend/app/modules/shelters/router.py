"""
Member 3 – Shelter Requirements & Cold-Night Trigger API Router.
Owned collections: shelter_requirements, weather_records.
Full contract: docs/API_DOCUMENTATION.md

All weather routes enforce role-based authentication via shared `require_roles`
and delegate authorization + coordinate resolution to `ShelterWeatherContextService`.
No JWT decoding or direct `shelters` collection access occurs in this module.
"""
from __future__ import annotations

from datetime import date as DateType, datetime, time, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.database.client import get_database
from app.middleware.auth_middleware import get_current_user, require_roles
from app.modules.inventory.adapters import build_reservation_check_adapter
from app.modules.shelters.adapters import IdentityShelterVerificationAdapter
from app.modules.shelters.repository import ShelterRepository
from app.modules.shelters.schemas import (
    PriorityFeedResponse,
    RequirementCreateRequest,
    RequirementListQuery,
    RequirementResponse,
    RequirementUpdateRequest,
    ShelterCurrentWeatherPayload,
    ShelterForecastPayload,
    ShelterHistoricalWeatherPayload,
    ShelterStoredHistoryPayload,
)
from app.modules.shelters.service import (
    ShelterRequirementService,
    ShelterWeatherContextService,
    ShelterWeatherService,
)
from app.modules.shelters.weather_client import (
    OpenMeteoWeatherClient,
    get_shared_http_client,
    validate_date_range,
)
from app.shared.enums import ItemCategory, RequirementStatus, UrgencyLevel, UserRole
from app.shared.exceptions import AppError
from app.shared.interfaces import ShelterVerificationPort
from app.shared.schemas import ApiResponse, CurrentUser

router = APIRouter(tags=["Member 3 - Shelters & Cold-Night Trigger"])


class _UnwiredShelterVerificationPort:
    """Fail-closed placeholder until Member 1 wires the real ShelterVerificationPort."""

    def is_shelter_verified(self, shelter_id: str) -> bool:
        raise AppError(
            message="Shelter verification service is not configured.",
            error_code="SHELTER_PORT_NOT_CONFIGURED",
            status_code=503,
        )

    def get_shelter_location(self, shelter_id: str) -> dict[str, Any] | None:
        raise AppError(
            message="Shelter location service is not configured.",
            error_code="SHELTER_PORT_NOT_CONFIGURED",
            status_code=503,
        )


def get_weather_context_service() -> ShelterWeatherContextService:
    """Provide `ShelterWeatherContextService` wired to real Member 1 identity data."""
    db = get_database()
    http_client = get_shared_http_client()
    weather_client = OpenMeteoWeatherClient(http_client=http_client)
    weather_service = ShelterWeatherService(weather_client=weather_client)
    repository = ShelterRepository(db)
    shelter_port: ShelterVerificationPort = IdentityShelterVerificationAdapter(db)
    return ShelterWeatherContextService(
        weather_service=weather_service,
        shelter_port=shelter_port,
        repository=repository,
    )


def get_requirement_service() -> ShelterRequirementService:
    """Provide `ShelterRequirementService` wired to real M1 identity & M2 reservation adapters."""
    db = get_database()
    http_client = get_shared_http_client()
    weather_client = OpenMeteoWeatherClient(http_client=http_client)
    weather_service = ShelterWeatherService(weather_client=weather_client)
    repository = ShelterRepository(db)
    shelter_port: ShelterVerificationPort = IdentityShelterVerificationAdapter(db)
    reservation_port = build_reservation_check_adapter(db)
    return ShelterRequirementService(
        repository=repository,
        shelter_port=shelter_port,
        reservation_port=reservation_port,
        weather_service=weather_service,
    )


@router.get("/shelters/status")
def shelters_module_status():
    return {"module": "shelters", "owner": "Member 3", "status": "scaffold_ready"}


# --- Priority Feed route (declared before any dynamic shelter-ID route) ---


@router.get(
    "/shelters/priority",
    response_model=ApiResponse[PriorityFeedResponse],
)
async def get_shelters_priority_feed(
    city: str | None = Query(default=None, max_length=100, description="Optional city filter"),
    cold_night_only: bool = Query(default=False, description="Filter to Cold-Night triggered shelters"),
    limit: int = Query(default=50, ge=1, le=200, description="Maximum shelters to return (1–200)"),
    _current_user: CurrentUser = Depends(get_current_user),
    service: ShelterRequirementService = Depends(get_requirement_service),
) -> ApiResponse[PriorityFeedResponse]:
    """Return shelters ranked by deterministic urgency score derived from Member 3 data."""
    feed = await service.get_priority_feed(
        city=city,
        cold_night_only=cold_night_only,
        limit=limit,
    )
    return ApiResponse(
        message="Shelter priority feed retrieved",
        data=feed,
    )


# --- Shelter Requirements CRUD routes ---


@router.post(
    "/requirements",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[RequirementResponse],
)
async def create_requirement(
    payload: RequirementCreateRequest,
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER)),
    service: ShelterRequirementService = Depends(get_requirement_service),
) -> ApiResponse[RequirementResponse]:
    """Create a requirement for the authenticated, verified shelter user."""
    created = await service.create_requirement(current_user, payload)
    return ApiResponse(
        message="Shelter requirement created",
        data=created,
    )


@router.get(
    "/requirements",
    response_model=ApiResponse[list[RequirementResponse]],
)
async def list_requirements(
    shelter_id: str | None = Query(default=None, min_length=1, description="Optional shelter filter (admin)"),
    category: ItemCategory | None = Query(default=None, description="Filter by item category"),
    status_filter: RequirementStatus | None = Query(
        default=None,
        alias="status",
        description="Filter by requirement status",
    ),
    urgency_level: UrgencyLevel | None = Query(default=None, description="Filter by urgency level"),
    limit: int = Query(default=100, ge=1, le=500, description="Maximum records to return (1–500)"),
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER, UserRole.ADMIN)),
    service: ShelterRequirementService = Depends(get_requirement_service),
) -> ApiResponse[list[RequirementResponse]]:
    """List shelter requirements (shelter sees own; admin may filter across shelters)."""
    query = RequirementListQuery(
        shelter_id=shelter_id,
        category=category,
        status=status_filter,
        urgency_level=urgency_level,
        limit=limit,
    )
    items = await service.list_requirements(current_user, query)
    return ApiResponse(
        message="Shelter requirements retrieved",
        data=items,
    )


@router.get(
    "/requirements/{requirement_id}",
    response_model=ApiResponse[RequirementResponse],
)
async def get_requirement(
    requirement_id: str,
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER, UserRole.ADMIN)),
    service: ShelterRequirementService = Depends(get_requirement_service),
) -> ApiResponse[RequirementResponse]:
    """Retrieve a single shelter requirement with owner or admin authorization."""
    requirement = await service.get_requirement(current_user, requirement_id)
    return ApiResponse(
        message="Shelter requirement retrieved",
        data=requirement,
    )


@router.patch(
    "/requirements/{requirement_id}",
    response_model=ApiResponse[RequirementResponse],
)
async def update_requirement(
    requirement_id: str,
    payload: RequirementUpdateRequest,
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER, UserRole.ADMIN)),
    service: ShelterRequirementService = Depends(get_requirement_service),
) -> ApiResponse[RequirementResponse]:
    """Update a shelter requirement and recalculate weather-driven urgency as needed."""
    updated = await service.update_requirement(current_user, requirement_id, payload)
    return ApiResponse(
        message="Shelter requirement updated",
        data=updated,
    )


@router.delete(
    "/requirements/{requirement_id}",
    response_model=ApiResponse[RequirementResponse],
)
async def close_requirement(
    requirement_id: str,
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER, UserRole.ADMIN)),
    service: ShelterRequirementService = Depends(get_requirement_service),
) -> ApiResponse[RequirementResponse]:
    """Soft-close a requirement after verifying no active reservation exists."""
    closed = await service.close_requirement(current_user, requirement_id)
    return ApiResponse(
        message="Shelter requirement closed",
        data=closed,
    )


# --- Authenticated `/me` routes (declared before `/{shelter_id}` routes) ---


@router.get(
    "/weather/me/current",
    response_model=ApiResponse[ShelterCurrentWeatherPayload],
)
async def get_my_current_weather(
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER)),
    context_service: ShelterWeatherContextService = Depends(get_weather_context_service),
) -> ApiResponse[ShelterCurrentWeatherPayload]:
    """Return current weather for the authenticated shelter user's own location."""
    context, weather = await context_service.get_current_weather_for_user(current_user)
    return ApiResponse(
        message="Current shelter weather retrieved",
        data=ShelterCurrentWeatherPayload(context=context, weather=weather),
    )


@router.get(
    "/weather/me/forecast",
    response_model=ApiResponse[ShelterForecastPayload],
)
async def get_my_weather_forecast(
    days: int = Query(default=7, ge=1, le=16, description="Number of forecast days (1–16)"),
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER)),
    context_service: ShelterWeatherContextService = Depends(get_weather_context_service),
) -> ApiResponse[ShelterForecastPayload]:
    """Return multi-day weather forecast for the authenticated shelter user's own location."""
    context, forecast = await context_service.get_forecast_for_user(current_user, days=days)
    return ApiResponse(
        message="Shelter weather forecast retrieved",
        data=ShelterForecastPayload(context=context, forecast=forecast),
    )


@router.get(
    "/weather/me/history",
    response_model=ApiResponse[ShelterHistoricalWeatherPayload],
)
async def get_my_historical_weather(
    start_date: DateType | None = Query(
        default=None,
        description="Start date (YYYY-MM-DD); defaults to 7 days before end_date",
    ),
    end_date: DateType | None = Query(
        default=None,
        description="End date (YYYY-MM-DD); defaults to today (UTC)",
    ),
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER)),
    context_service: ShelterWeatherContextService = Depends(get_weather_context_service),
) -> ApiResponse[ShelterHistoricalWeatherPayload]:
    """Return historical daily weather for the authenticated shelter user's own location."""
    resolved_end = end_date or datetime.now(timezone.utc).date()
    resolved_start = start_date or (resolved_end - timedelta(days=6))
    validate_date_range(resolved_start, resolved_end)

    context, history = await context_service.get_historical_weather_for_user(
        current_user,
        start_date=resolved_start,
        end_date=resolved_end,
    )
    return ApiResponse(
        message="Historical shelter weather retrieved",
        data=ShelterHistoricalWeatherPayload(context=context, history=history),
    )


# --- Shelter-scoped routes (owner or admin authorization enforced) ---


@router.get(
    "/weather/{shelter_id}/latest",
    response_model=ApiResponse[ShelterCurrentWeatherPayload],
)
async def get_shelter_latest_weather(
    shelter_id: str,
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER, UserRole.ADMIN)),
    context_service: ShelterWeatherContextService = Depends(get_weather_context_service),
) -> ApiResponse[ShelterCurrentWeatherPayload]:
    """Return latest weather for an authorized shelter (owner or admin only)."""
    context, weather = await context_service.get_current_weather_for_user(
        current_user,
        target_shelter_id=shelter_id,
    )
    return ApiResponse(
        message="Latest shelter weather retrieved",
        data=ShelterCurrentWeatherPayload(context=context, weather=weather),
    )


@router.get(
    "/weather/{shelter_id}/history",
    response_model=ApiResponse[ShelterStoredHistoryPayload],
)
async def get_shelter_weather_history(
    shelter_id: str,
    limit: int = Query(default=24, ge=1, le=365, description="Maximum records to return"),
    start_date: DateType | None = Query(default=None, description="Optional start date (YYYY-MM-DD)"),
    end_date: DateType | None = Query(default=None, description="Optional end date (YYYY-MM-DD)"),
    current_user: CurrentUser = Depends(require_roles(UserRole.SHELTER, UserRole.ADMIN)),
    context_service: ShelterWeatherContextService = Depends(get_weather_context_service),
) -> ApiResponse[ShelterStoredHistoryPayload]:
    """Return persisted weather snapshot history for an authorized shelter (owner or admin only)."""
    if start_date is not None and end_date is not None:
        validate_date_range(start_date, end_date)

    start_at = (
        datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        if start_date is not None
        else None
    )
    end_at = (
        datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        if end_date is not None
        else None
    )

    context = await context_service.resolve_shelter_context(
        current_user,
        target_shelter_id=shelter_id,
    )
    records = await context_service.get_stored_weather_history(
        current_user,
        target_shelter_id=shelter_id,
        limit=limit,
        start_at=start_at,
        end_at=end_at,
    )
    return ApiResponse(
        message="Stored shelter weather history retrieved",
        data=ShelterStoredHistoryPayload(context=context, records=records),
    )
