"""FastAPI router for Member 4 — Handover, OTP, Investigations, Ledger, Reconciliation & SLA.

All 18 endpoints follow architecture/04_API_SPECIFICATION.md exactly.
NOTE: `/ledger` exposes ONLY GET endpoints — zero POST/PUT/PATCH/DELETE mutation routes.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status

from app.modules.custody_ledger.constants import ActorRole
from app.modules.custody_ledger.dependencies import (
    get_current_user,
    get_custody_service,
    get_ledger_service,
    require_idempotency_key,
)
from app.modules.custody_ledger.errors import CustodyForbiddenError
from app.modules.custody_ledger.schemas import (
    DispatchRequest,
    DonorAcknowledgeRequest,
    DonorAcknowledgeResponse,
    GenerateOtpRequest,
    GenerateOtpResponse,
    HandoverResponse,
    LedgerEntryResponse,
    PaginatedResponse,
    ResolveInvestigationRequest,
    ShelterCountRequest,
    ShelterCountResponse,
    UnlockOtpRequest,
    VerifyChainResponse,
)
from app.modules.custody_ledger.service import CustodyService, LedgerService
from app.modules.custody_ledger.stubs import AuthenticatedActor

router = APIRouter(tags=["Custody & Honest Ledger (Member 4)"])


def _require_admin(actor: AuthenticatedActor) -> None:
    if actor.role != ActorRole.ADMIN.value:
        raise CustodyForbiddenError("Administrator privileges required.")


def _correlation_id(request: Request) -> str | None:
    return getattr(request.state, "correlation_id", None)


# ---------------------------------------------------------------------------
# Section 11: Dispatch & Handovers
# ---------------------------------------------------------------------------


@router.post(
    "/handovers/dispatch",
    response_model=HandoverResponse,
    status_code=status.HTTP_201_CREATED,
)
def dispatch_reservation(
    payload: DispatchRequest,
    request: Request,
    idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.dispatch_reservation(
        actor,
        reservation_id=payload.reservation_id,
        dispatched_qty=payload.dispatched_qty,
        idempotency_key=idempotency_key,
        correlation_id=_correlation_id(request),
    )


@router.get("/handovers", response_model=PaginatedResponse)
def list_handovers(
    status_filter: str | None = Query(default=None, alias="status"),
    overdue: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.list_handovers(
        actor,
        status=status_filter,
        overdue=overdue,
        page=page,
        page_size=page_size,
    )


@router.get("/handovers/{handover_id}")
def get_handover(
    handover_id: str,
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.get_handover_detail(actor, handover_id)


# ---------------------------------------------------------------------------
# Section 12: OTP Generation, Shelter Count & Admin Unlock
# ---------------------------------------------------------------------------


@router.post(
    "/handovers/{handover_id}/otp",
    response_model=GenerateOtpResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_otp(
    handover_id: str,
    _payload: GenerateOtpRequest | None = None,
    idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.generate_otp_for_handover(
        actor,
        handover_id=handover_id,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/handovers/{handover_id}/shelter-count",
    response_model=ShelterCountResponse,
)
def submit_shelter_count(
    handover_id: str,
    payload: ShelterCountRequest,
    request: Request,
    idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.submit_shelter_count(
        actor,
        handover_id=handover_id,
        otp_code=payload.otp_code,
        received_qty=payload.received_qty,
        note=payload.note,
        idempotency_key=idempotency_key,
        correlation_id=_correlation_id(request),
    )


@router.post("/admin/handovers/{handover_id}/unlock-otp")
def unlock_otp(
    handover_id: str,
    payload: UnlockOtpRequest | None = None,
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return service.admin_unlock_otp(
        actor,
        handover_id=handover_id,
        reason=payload.reason if payload else None,
    )


# ---------------------------------------------------------------------------
# Section 13: Donor Independent Acknowledgement
# ---------------------------------------------------------------------------


@router.post(
    "/handovers/{handover_id}/acknowledge",
    response_model=DonorAcknowledgeResponse,
)
def acknowledge_handover(
    handover_id: str,
    payload: DonorAcknowledgeRequest,
    request: Request,
    idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.donor_acknowledge(
        actor,
        handover_id=handover_id,
        decision=payload.decision,
        note=payload.note,
        idempotency_key=idempotency_key,
        correlation_id=_correlation_id(request),
    )


# ---------------------------------------------------------------------------
# Section 14: Honest Ledger (READ-ONLY API!) & Reconciliation
# ---------------------------------------------------------------------------


@router.get("/ledger", response_model=PaginatedResponse)
def list_ledger_entries(
    lot_id: str | None = Query(default=None),
    handover_id: str | None = Query(default=None),
    shelter_id: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    from_entry: int | None = Query(default=None, ge=1),
    to_entry: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: AuthenticatedActor = Depends(get_current_user),
    ledger_service: LedgerService = Depends(get_ledger_service),
) -> dict[str, Any]:
    return ledger_service.list_entries(
        actor,
        lot_id=lot_id,
        handover_id=handover_id,
        shelter_id=shelter_id,
        event_type=event_type,
        from_entry=from_entry,
        to_entry=to_entry,
        page=page,
        page_size=page_size,
    )


# Declared BEFORE `/ledger/{entry_number}` so FastAPI matches it cleanly.
@router.get("/ledger/verify-chain", response_model=VerifyChainResponse)
def verify_ledger_chain(
    actor: AuthenticatedActor = Depends(get_current_user),
    ledger_service: LedgerService = Depends(get_ledger_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return ledger_service.verify_chain()


@router.get("/ledger/{entry_number}", response_model=LedgerEntryResponse)
def get_ledger_entry(
    entry_number: int,
    actor: AuthenticatedActor = Depends(get_current_user),
    ledger_service: LedgerService = Depends(get_ledger_service),
) -> dict[str, Any]:
    return ledger_service.get_entry_by_number(actor, entry_number)


@router.get("/admin/reconciliation/latest")
def get_latest_reconciliation(
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return service.get_latest_reconciliation()


@router.post("/admin/reconciliation/run")
def run_reconciliation_now(
    request: Request,
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return service.trigger_reconciliation(correlation_id=_correlation_id(request))


# ---------------------------------------------------------------------------
# Section 15: Investigations
# ---------------------------------------------------------------------------


@router.get("/investigations", response_model=PaginatedResponse)
def list_investigations(
    status_filter: str | None = Query(default=None, alias="status"),
    reason: str | None = Query(default=None),
    assigned_admin_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.list_investigations(
        actor,
        status=status_filter,
        reason=reason,
        assigned_admin_id=assigned_admin_id,
        page=page,
        page_size=page_size,
    )


@router.get("/investigations/{inv_id}")
def get_investigation(
    inv_id: str,
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    return service.get_investigation_detail(actor, inv_id)


@router.post("/investigations/{inv_id}/claim")
def claim_investigation(
    inv_id: str,
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return service.claim_investigation(actor, inv_id)


@router.post("/investigations/{inv_id}/resolve")
def resolve_investigation(
    inv_id: str,
    payload: ResolveInvestigationRequest,
    request: Request,
    _idempotency_key: str = Depends(require_idempotency_key),
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return service.resolve_investigation(
        actor,
        investigation_id=inv_id,
        found_at_shelter_qty=payload.found_at_shelter_qty,
        returned_to_donor_qty=payload.returned_to_donor_qty,
        confirmed_lost_qty=payload.confirmed_lost_qty,
        evidence_note=payload.evidence_note,
        over_receipt_note=payload.over_receipt_note.value if payload.over_receipt_note else None,
        correlation_id=_correlation_id(request),
    )


# ---------------------------------------------------------------------------
# Section 16: SLA Overdue & Admin Dashboard Overview
# ---------------------------------------------------------------------------


@router.get("/admin/sla-overdue")
def get_sla_overdue(
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return service.get_sla_overdue()


@router.get("/admin/dashboard/overview")
def get_admin_dashboard_overview(
    actor: AuthenticatedActor = Depends(get_current_user),
    service: CustodyService = Depends(get_custody_service),
) -> dict[str, Any]:
    _require_admin(actor)
    return service.get_admin_dashboard_overview()
