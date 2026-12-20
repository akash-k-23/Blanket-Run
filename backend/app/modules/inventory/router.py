"""FastAPI router for Member 2 (Collection Points, Inventory Lots & Reservations)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status

from app.modules.identity.constants import UserRole
from app.modules.identity.dependencies import get_current_user, require_role
from app.modules.identity.schemas import CurrentUser
from app.modules.inventory.constants import ItemType, LotStatus, ReservationStatus
from app.modules.inventory.dependencies import (
    get_inventory_service,
    require_idempotency_key,
)
from app.modules.inventory.schemas import (
    CollectionPointCreate,
    CollectionPointResponse,
    CollectionPointUpdate,
    InventoryLotCreate,
    InventoryLotResponse,
    InventorySummaryResponse,
    InventoryWithdrawRequest,
    PaginatedResponse,
    ReservationCancelRequest,
    ReservationCreate,
    ReservationResponse,
)
from app.modules.inventory.service import InventoryService

router = APIRouter(tags=["Inventory & Reservations"])


def _corr_id(request: Request) -> str | None:
    return getattr(request.state, "correlation_id", None)


# ---------------------------------------------------------------------------
# Collection Points
# ---------------------------------------------------------------------------

@router.post(
    "/collection-points",
    response_model=CollectionPointResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_collection_point(
    payload: CollectionPointCreate,
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: InventoryService = Depends(get_inventory_service),
) -> CollectionPointResponse:
    return service.create_collection_point(current_user, payload)


@router.get(
    "/collection-points",
    response_model=PaginatedResponse[CollectionPointResponse],
)
def list_collection_points(
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR, UserRole.ADMIN)),
    service: InventoryService = Depends(get_inventory_service),
) -> PaginatedResponse[CollectionPointResponse]:
    return service.list_collection_points(
        current_user, is_active=is_active, page=page, page_size=page_size
    )


@router.patch(
    "/collection-points/{cp_id}",
    response_model=CollectionPointResponse,
)
def update_collection_point(
    cp_id: str,
    payload: CollectionPointUpdate,
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: InventoryService = Depends(get_inventory_service),
) -> CollectionPointResponse:
    return service.update_collection_point(current_user, cp_id, payload)


# ---------------------------------------------------------------------------
# Inventory Lots
# ---------------------------------------------------------------------------

@router.post(
    "/inventory/lots",
    response_model=InventoryLotResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_lot(
    request: Request,
    payload: InventoryLotCreate,
    idempotency_key: str = Depends(require_idempotency_key),
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: InventoryService = Depends(get_inventory_service),
) -> InventoryLotResponse:
    return service.create_lot(
        current_user,
        payload,
        idempotency_key=idempotency_key,
        correlation_id=_corr_id(request),
    )


@router.get(
    "/inventory/lots",
    response_model=PaginatedResponse[InventoryLotResponse],
)
def list_lots(
    item_type: ItemType | None = Query(default=None),
    status_filter: LotStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR, UserRole.ADMIN)),
    service: InventoryService = Depends(get_inventory_service),
) -> PaginatedResponse[InventoryLotResponse]:
    return service.list_lots(
        current_user,
        item_type=item_type.value if item_type else None,
        status=status_filter.value if status_filter else None,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/inventory/summary",
    response_model=InventorySummaryResponse,
)
def get_inventory_summary(
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR, UserRole.ADMIN)),
    service: InventoryService = Depends(get_inventory_service),
) -> InventorySummaryResponse:
    return service.get_summary(current_user)


@router.get(
    "/inventory/lots/{lot_id}",
    response_model=InventoryLotResponse,
)
def get_lot(
    lot_id: str,
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR, UserRole.ADMIN)),
    service: InventoryService = Depends(get_inventory_service),
) -> InventoryLotResponse:
    return service.get_lot(current_user, lot_id)


@router.post(
    "/inventory/lots/{lot_id}/withdraw",
    response_model=InventoryLotResponse,
)
def withdraw_stock(
    request: Request,
    lot_id: str,
    payload: InventoryWithdrawRequest,
    idempotency_key: str = Depends(require_idempotency_key),
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: InventoryService = Depends(get_inventory_service),
) -> InventoryLotResponse:
    return service.withdraw_stock(
        current_user,
        lot_id,
        payload,
        idempotency_key=idempotency_key,
        correlation_id=_corr_id(request),
    )


# ---------------------------------------------------------------------------
# Reservations
# ---------------------------------------------------------------------------

@router.post(
    "/reservations",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reservation(
    request: Request,
    payload: ReservationCreate,
    idempotency_key: str = Depends(require_idempotency_key),
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR)),
    service: InventoryService = Depends(get_inventory_service),
) -> ReservationResponse:
    return service.create_reservation(
        current_user,
        payload,
        idempotency_key=idempotency_key,
        correlation_id=_corr_id(request),
    )


@router.get(
    "/reservations",
    response_model=PaginatedResponse[ReservationResponse],
)
def list_reservations(
    status_filter: ReservationStatus | None = Query(default=None, alias="status"),
    lot_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: CurrentUser = Depends(get_current_user),
    service: InventoryService = Depends(get_inventory_service),
) -> PaginatedResponse[ReservationResponse]:
    return service.list_reservations(
        current_user,
        status=status_filter.value if status_filter else None,
        lot_id=lot_id,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/reservations/{res_id}",
    response_model=ReservationResponse,
)
def get_reservation(
    res_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    service: InventoryService = Depends(get_inventory_service),
) -> ReservationResponse:
    return service.get_reservation(current_user, res_id)


@router.post(
    "/reservations/{res_id}/cancel",
    response_model=ReservationResponse,
)
def cancel_reservation(
    request: Request,
    res_id: str,
    idempotency_key: str = Depends(require_idempotency_key),
    payload: ReservationCancelRequest = ReservationCancelRequest(),
    current_user: CurrentUser = Depends(require_role(UserRole.DONOR, UserRole.ADMIN)),
    service: InventoryService = Depends(get_inventory_service),
) -> ReservationResponse:
    return service.cancel_reservation(
        current_user,
        res_id,
        payload,
        idempotency_key=idempotency_key,
        correlation_id=_corr_id(request),
    )
