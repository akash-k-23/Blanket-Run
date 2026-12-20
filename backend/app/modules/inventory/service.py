"""Business logic & cross-module orchestration for Member 2 (Donation & Inventory)."""

from __future__ import annotations

from typing import Any

from pymongo.errors import DuplicateKeyError

from app.core.database import run_with_optional_transaction
from app.core.powertools import logger
from app.modules.identity.constants import UserRole
from app.modules.identity.schemas import CurrentUser
from app.modules.identity.service import IdentityService
from app.modules.inventory.constants import (
    COLLECTION_POINT_ID_PREFIX,
    INVENTORY_STATE_FIELDS,
    LOT_ID_PREFIX,
    RESERVATION_ID_PREFIX,
    SHORT_STATE_TO_FIELD,
    LotStatus,
    ReservationStatus,
    compute_balance_sum,
    is_lot_balanced,
    new_id,
    utc_now,
)
from app.modules.inventory.errors import (
    ActiveStockExistsError,
    BalanceInvariantViolationError,
    IdempotencyConflictError,
    InsufficientStockError,
    InvalidStateTransitionError,
    InventoryForbiddenError,
    InventoryNotFoundError,
    InventoryValidationError,
)
from app.modules.inventory.repository import InventoryRepository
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
from app.modules.inventory.stubs import (
    LedgerServiceProtocol,
    NoOpLedgerService,
    NoOpRequestService,
    RequestServiceProtocol,
    compute_request_hash,
)


class InventoryService:
    """Owns collection points, inventory lots, stock reservations, and 7-state balance."""

    def __init__(
        self,
        repo: InventoryRepository,
        identity_service: IdentityService | None = None,
        request_service: RequestServiceProtocol | None = None,
        ledger_service: LedgerServiceProtocol | None = None,
    ) -> None:
        self.repo = repo
        self.identity_service = identity_service
        self.request_service = request_service or NoOpRequestService()
        self.ledger_service = ledger_service or NoOpLedgerService()

    # ------------------------------------------------------------------
    # Internal Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _require_donor_profile(current_user: CurrentUser) -> str:
        if current_user.role != UserRole.DONOR.value or not current_user.profile_id:
            raise InventoryForbiddenError(
                message="A donor profile is required to perform this action.",
                code="DONOR_PROFILE_REQUIRED",
            )
        return current_user.profile_id

    @staticmethod
    def _to_cp_response(doc: dict[str, Any]) -> CollectionPointResponse:
        return CollectionPointResponse(
            id=doc["_id"],
            donor_id=doc["donor_id"],
            name=doc["name"],
            address_text=doc["address_text"],
            city=doc["city"],
            state=doc["state"],
            postal_code=doc["postal_code"],
            operating_hours=doc.get("operating_hours"),
            contact_phone=doc["contact_phone"],
            is_active=doc["is_active"],
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    @staticmethod
    def _to_lot_response(
        doc: dict[str, Any],
        *,
        cp_name: str | None = None,
        ledger_entry_number: int | None = None,
        replayed: bool = False,
    ) -> InventoryLotResponse:
        return InventoryLotResponse(
            id=doc["_id"],
            donor_id=doc["donor_id"],
            collection_point_id=doc["collection_point_id"],
            collection_point_name=cp_name,
            item_type=doc["item_type"],
            condition=doc["condition"],
            size_label=doc.get("size_label"),
            description=doc.get("description"),
            total_registered_qty=doc["total_registered_qty"],
            available_qty=doc["available_qty"],
            reserved_qty=doc["reserved_qty"],
            in_transit_qty=doc["in_transit_qty"],
            delivered_qty=doc["delivered_qty"],
            unaccounted_qty=doc["unaccounted_qty"],
            withdrawn_qty=doc["withdrawn_qty"],
            lost_qty=doc["lost_qty"],
            balance_sum=compute_balance_sum(doc),
            is_balanced=is_lot_balanced(doc),
            version=doc["version"],
            status=doc["status"],
            ledger_entry_number=ledger_entry_number
            if ledger_entry_number is not None
            else doc.get("ledger_entry_number"),
            replayed=replayed,
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    @staticmethod
    def _to_reservation_response(
        doc: dict[str, Any],
        *,
        lot: dict[str, Any] | None = None,
        ledger_entry_number: int | None = None,
        replayed: bool = False,
    ) -> ReservationResponse:
        return ReservationResponse(
            id=doc["_id"],
            lot_id=doc["lot_id"],
            donor_id=doc["donor_id"],
            shelter_id=doc["shelter_id"],
            shelter_request_id=doc.get("shelter_request_id"),
            item_type=doc["item_type"],
            reserved_qty=doc["reserved_qty"],
            dispatched_qty=doc["dispatched_qty"],
            released_qty=doc["released_qty"],
            status=doc["status"],
            over_allocated_warning=doc.get("over_allocated_warning", False),
            notes=doc.get("notes"),
            cancelled_reason=doc.get("cancelled_reason"),
            dispatched_at=doc.get("dispatched_at"),
            cancelled_at=doc.get("cancelled_at"),
            lot_available_qty=lot["available_qty"] if lot else None,
            lot_reserved_qty=lot["reserved_qty"] if lot else None,
            ledger_entry_number=ledger_entry_number
            if ledger_entry_number is not None
            else doc.get("ledger_entry_number"),
            replayed=replayed,
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )

    def _assert_lot_balanced(self, lot: dict[str, Any]) -> None:
        if not is_lot_balanced(lot):
            raise BalanceInvariantViolationError(
                message=f"Inventory conservation invariant failed for lot {lot['_id']}.",
                details={
                    "lot_id": lot["_id"],
                    "total_registered_qty": lot.get("total_registered_qty"),
                    "balance_sum": compute_balance_sum(lot),
                },
            )

    # ------------------------------------------------------------------
    # Collection Points
    # ------------------------------------------------------------------

    def create_collection_point(
        self, current_user: CurrentUser, payload: CollectionPointCreate
    ) -> CollectionPointResponse:
        donor_id = self._require_donor_profile(current_user)
        now = utc_now()
        doc = {
            "_id": new_id(COLLECTION_POINT_ID_PREFIX),
            "donor_id": donor_id,
            "name": payload.name,
            "address_text": payload.address_text,
            "city": payload.city,
            "state": payload.state,
            "postal_code": payload.postal_code,
            "operating_hours": payload.operating_hours.strip() if payload.operating_hours else None,
            "contact_phone": payload.contact_phone,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        self.repo.insert_collection_point(doc)
        logger.info(
            "Collection point created",
            extra={"collection_point_id": doc["_id"], "donor_id": donor_id},
        )
        return self._to_cp_response(doc)

    def list_collection_points(
        self,
        current_user: CurrentUser,
        *,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[CollectionPointResponse]:
        query: dict[str, Any] = {}
        if current_user.role == UserRole.DONOR.value:
            query["donor_id"] = self._require_donor_profile(current_user)
        elif current_user.role != UserRole.ADMIN.value:
            raise InventoryForbiddenError()

        if is_active is not None:
            query["is_active"] = is_active

        docs, total = self.repo.list_collection_points(query, page=page, page_size=page_size)
        return PaginatedResponse(
            items=[self._to_cp_response(doc) for doc in docs],
            page=page,
            page_size=page_size,
            total=total,
            has_next=(page * page_size) < total,
        )

    def update_collection_point(
        self,
        current_user: CurrentUser,
        cp_id: str,
        payload: CollectionPointUpdate,
    ) -> CollectionPointResponse:
        donor_id = self._require_donor_profile(current_user)
        existing = self.repo.get_collection_point(cp_id)
        if not existing:
            raise InventoryNotFoundError(
                message="Collection point not found.",
                code="COLLECTION_POINT_NOT_FOUND",
                details={"collection_point_id": cp_id},
            )
        if existing["donor_id"] != donor_id:
            raise InventoryForbiddenError(
                message="You can only modify your own collection points."
            )

        updates = payload.model_dump(exclude_unset=True)
        if (
            updates.get("is_active") is False
            and existing.get("is_active") is True
            and self.repo.has_active_stock_at_collection_point(cp_id)
        ):
            raise ActiveStockExistsError(cp_id)

        for str_field in ("name", "address_text", "city", "state", "postal_code", "contact_phone"):
            if str_field in updates and isinstance(updates[str_field], str):
                cleaned = updates[str_field].strip()
                if not cleaned:
                    raise InventoryValidationError(f"{str_field} must not be blank.")
                updates[str_field] = cleaned

        if "operating_hours" in updates and isinstance(updates["operating_hours"], str):
            updates["operating_hours"] = updates["operating_hours"].strip() or None

        updates["updated_at"] = utc_now()
        updated = self.repo.update_collection_point(cp_id, updates)
        if not updated:
            raise InventoryNotFoundError(code="COLLECTION_POINT_NOT_FOUND")
        return self._to_cp_response(updated)

    # ------------------------------------------------------------------
    # Inventory Lots
    # ------------------------------------------------------------------

    def create_lot(
        self,
        current_user: CurrentUser,
        payload: InventoryLotCreate,
        *,
        idempotency_key: str,
        correlation_id: str | None = None,
    ) -> InventoryLotResponse:
        donor_id = self._require_donor_profile(current_user)
        req_hash = compute_request_hash(
            {"donor_id": donor_id, "action": "create_lot", **payload.model_dump(mode="json")}
        )

        # Idempotency check BEFORE mutating state
        existing_lot = self.repo.get_lot_by_idempotency_key(idempotency_key)
        if existing_lot:
            if existing_lot.get("idempotency_request_hash") != req_hash:
                raise IdempotencyConflictError(idempotency_key)
            cp_names = self.repo.get_collection_point_names([existing_lot["collection_point_id"]])
            return self._to_lot_response(
                existing_lot,
                cp_name=cp_names.get(existing_lot["collection_point_id"]),
                replayed=True,
            )

        cp = self.repo.get_collection_point(payload.collection_point_id)
        if not cp:
            raise InventoryNotFoundError(
                message="Collection point not found.",
                code="COLLECTION_POINT_NOT_FOUND",
                details={"collection_point_id": payload.collection_point_id},
            )
        if cp["donor_id"] != donor_id:
            raise InventoryForbiddenError(
                message="You can only register inventory at your own collection points."
            )
        if not cp.get("is_active", False):
            raise InvalidStateTransitionError(
                message="Cannot register new inventory at an inactive collection point.",
                details={"collection_point_id": cp["_id"]},
            )

        now = utc_now()
        lot_doc = {
            "_id": new_id(LOT_ID_PREFIX),
            "donor_id": donor_id,
            "collection_point_id": cp["_id"],
            "item_type": payload.item_type.value,
            "condition": payload.condition.value,
            "size_label": payload.size_label.strip() if payload.size_label else None,
            "description": payload.description.strip() if payload.description else None,
            "total_registered_qty": payload.quantity,
            "available_qty": payload.quantity,
            "reserved_qty": 0,
            "in_transit_qty": 0,
            "delivered_qty": 0,
            "unaccounted_qty": 0,
            "withdrawn_qty": 0,
            "lost_qty": 0,
            "version": 1,
            "status": LotStatus.OPEN.value,
            "idempotency_key": idempotency_key,
            "idempotency_request_hash": req_hash,
            "withdraw_history": [],
            "ledger_entry_number": None,
            "created_at": now,
            "updated_at": now,
        }

        def _op(session: Any) -> tuple[dict[str, Any], int | None]:
            self.repo.insert_lot(lot_doc, session=session)
            ledger_entry = self.ledger_service.append_event(
                session,
                event_type="LOT_REGISTERED",
                actor_user_id=current_user.user_id,
                actor_role=current_user.role,
                lot_id=lot_doc["_id"],
                donor_id=donor_id,
                qty_deltas={"available": payload.quantity},
                metadata={
                    "item_type": lot_doc["item_type"],
                    "condition": lot_doc["condition"],
                    "total_registered_qty": payload.quantity,
                    "collection_point_id": cp["_id"],
                },
                correlation_id=correlation_id,
            )
            entry_num = ledger_entry.get("entry_number") if isinstance(ledger_entry, dict) else None
            if entry_num is not None:
                self.repo.set_lot_ledger_entry_number(lot_doc["_id"], entry_num, session=session)
                lot_doc["ledger_entry_number"] = entry_num
            return lot_doc, entry_num

        try:
            created, entry_num = run_with_optional_transaction(self.repo.db, _op)[0]
        except DuplicateKeyError:
            # Handle race condition on identical Idempotency-Key
            replayed = self.repo.get_lot_by_idempotency_key(idempotency_key)
            if replayed and replayed.get("idempotency_request_hash") == req_hash:
                return self._to_lot_response(replayed, cp_name=cp["name"], replayed=True)
            raise IdempotencyConflictError(idempotency_key)

        logger.info(
            "Inventory lot registered",
            extra={
                "lot_id": created["_id"],
                "donor_id": donor_id,
                "item_type": created["item_type"],
                "quantity": payload.quantity,
                "correlation_id": correlation_id,
            },
        )
        return self._to_lot_response(created, cp_name=cp["name"], ledger_entry_number=entry_num)

    def list_lots(
        self,
        current_user: CurrentUser,
        *,
        item_type: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[InventoryLotResponse]:
        query: dict[str, Any] = {}
        if current_user.role == UserRole.DONOR.value:
            query["donor_id"] = self._require_donor_profile(current_user)
        elif current_user.role != UserRole.ADMIN.value:
            raise InventoryForbiddenError()

        if item_type:
            query["item_type"] = item_type
        if status:
            query["status"] = status

        docs, total = self.repo.list_lots(query, page=page, page_size=page_size)
        cp_names = self.repo.get_collection_point_names([d["collection_point_id"] for d in docs])
        return PaginatedResponse(
            items=[
                self._to_lot_response(doc, cp_name=cp_names.get(doc["collection_point_id"]))
                for doc in docs
            ],
            page=page,
            page_size=page_size,
            total=total,
            has_next=(page * page_size) < total,
        )

    def get_lot(self, current_user: CurrentUser, lot_id: str) -> InventoryLotResponse:
        lot = self.repo.get_lot(lot_id)
        if not lot:
            raise InventoryNotFoundError(
                message="Inventory lot not found.",
                code="LOT_NOT_FOUND",
                details={"lot_id": lot_id},
            )
        if current_user.role == UserRole.DONOR.value:
            donor_id = self._require_donor_profile(current_user)
            if lot["donor_id"] != donor_id:
                raise InventoryForbiddenError(
                    message="You can only view your own inventory lots."
                )
        elif current_user.role != UserRole.ADMIN.value:
            raise InventoryForbiddenError()

        cp_names = self.repo.get_collection_point_names([lot["collection_point_id"]])
        return self._to_lot_response(lot, cp_name=cp_names.get(lot["collection_point_id"]))

    def withdraw_stock(
        self,
        current_user: CurrentUser,
        lot_id: str,
        payload: InventoryWithdrawRequest,
        *,
        idempotency_key: str,
        correlation_id: str | None = None,
    ) -> InventoryLotResponse:
        donor_id = self._require_donor_profile(current_user)
        existing = self.repo.get_lot(lot_id)
        if not existing:
            raise InventoryNotFoundError(
                message="Inventory lot not found.",
                code="LOT_NOT_FOUND",
                details={"lot_id": lot_id},
            )
        if existing["donor_id"] != donor_id:
            raise InventoryForbiddenError(
                message="You can only withdraw stock from your own inventory lots."
            )

        req_hash = compute_request_hash(
            {
                "donor_id": donor_id,
                "lot_id": lot_id,
                "action": "withdraw",
                **payload.model_dump(mode="json"),
            }
        )

        # Replay check against embedded withdraw_history
        for entry in existing.get("withdraw_history", []):
            if entry.get("idempotency_key") == idempotency_key:
                if entry.get("request_hash") != req_hash:
                    raise IdempotencyConflictError(idempotency_key)
                cp_names = self.repo.get_collection_point_names([existing["collection_point_id"]])
                return self._to_lot_response(
                    existing,
                    cp_name=cp_names.get(existing["collection_point_id"]),
                    ledger_entry_number=entry.get("ledger_entry_number"),
                    replayed=True,
                )

        now = utc_now()
        idemp_record = {
            "idempotency_key": idempotency_key,
            "request_hash": req_hash,
            "quantity": payload.quantity,
            "reason": payload.reason,
            "ledger_entry_number": None,
            "withdrawn_at": now,
        }

        def _op(session: Any) -> tuple[dict[str, Any], int | None]:
            updated = self.repo.atomic_withdraw_stock(
                lot_id, payload.quantity, idemp_record, now, session=session
            )
            if updated is None:
                latest = self.repo.get_lot(lot_id, session=session) or existing
                for rec in latest.get("withdraw_history", []):
                    if rec.get("idempotency_key") == idempotency_key:
                        if rec.get("request_hash") != req_hash:
                            raise IdempotencyConflictError(idempotency_key)
                        return latest, rec.get("ledger_entry_number")
                raise InsufficientStockError(
                    lot_id=lot_id,
                    available_qty=latest["available_qty"],
                    requested_qty=payload.quantity,
                )
            updated = self.repo.set_lot_status_if_changed(updated, now, session=session)
            self._assert_lot_balanced(updated)

            ledger_entry = self.ledger_service.append_event(
                session,
                event_type="STOCK_WITHDRAWN",
                actor_user_id=current_user.user_id,
                actor_role=current_user.role,
                lot_id=lot_id,
                donor_id=donor_id,
                qty_deltas={"available": -payload.quantity, "withdrawn": payload.quantity},
                metadata={"reason": payload.reason, "quantity": payload.quantity},
                correlation_id=correlation_id,
            )
            entry_num = ledger_entry.get("entry_number") if isinstance(ledger_entry, dict) else None
            return updated, entry_num

        updated_lot, entry_num = run_with_optional_transaction(self.repo.db, _op)[0]
        cp_names = self.repo.get_collection_point_names([updated_lot["collection_point_id"]])
        logger.info(
            "Inventory stock withdrawn",
            extra={
                "lot_id": lot_id,
                "donor_id": donor_id,
                "quantity": payload.quantity,
                "correlation_id": correlation_id,
            },
        )
        return self._to_lot_response(
            updated_lot,
            cp_name=cp_names.get(updated_lot["collection_point_id"]),
            ledger_entry_number=entry_num,
        )

    def get_summary(self, current_user: CurrentUser) -> InventorySummaryResponse:
        query: dict[str, Any] = {}
        scope = "GLOBAL"
        if current_user.role == UserRole.DONOR.value:
            query["donor_id"] = self._require_donor_profile(current_user)
            scope = "DONOR"
        elif current_user.role != UserRole.ADMIN.value:
            raise InventoryForbiddenError()

        agg = self.repo.aggregate_summary(query)
        sum_states = sum(agg[field] for field in INVENTORY_STATE_FIELDS)
        return InventorySummaryResponse(
            scope=scope,
            is_balanced=(sum_states == agg["total_registered_qty"]),
            **agg,
        )

    # ------------------------------------------------------------------
    # Reservations
    # ------------------------------------------------------------------

    def create_reservation(
        self,
        current_user: CurrentUser,
        payload: ReservationCreate,
        *,
        idempotency_key: str,
        correlation_id: str | None = None,
    ) -> ReservationResponse:
        donor_id = self._require_donor_profile(current_user)
        req_hash = compute_request_hash(
            {"donor_id": donor_id, "action": "reserve", **payload.model_dump(mode="json")}
        )

        # Idempotency check FIRST before any state mutation
        existing_res = self.repo.get_reservation_by_idempotency_key(idempotency_key)
        if existing_res:
            if existing_res.get("idempotency_request_hash") != req_hash:
                raise IdempotencyConflictError(idempotency_key)
            lot = self.repo.get_lot(existing_res["lot_id"])
            return self._to_reservation_response(existing_res, lot=lot, replayed=True)

        # Verify donor (respecting system_settings.policy_config.require_donor_verification)
        # and ALWAYS verify shelter (only verified shelters can receive donations).
        if self.identity_service is None:
            raise InventoryValidationError(
                message="IdentityService is not wired for verification checks.",
                code="IDENTITY_SERVICE_MISSING",
            )
        self.identity_service.get_donor_verified_or_raise(donor_id)
        self.identity_service.get_shelter_verified_or_raise(payload.shelter_id)

        lot = self.repo.get_lot(payload.lot_id)
        if not lot:
            raise InventoryNotFoundError(
                message="Inventory lot not found.",
                code="LOT_NOT_FOUND",
                details={"lot_id": payload.lot_id},
            )
        if lot["donor_id"] != donor_id:
            raise InventoryForbiddenError(
                message="You can only reserve stock from your own inventory lots."
            )

        # Optional shelter_request_id validation (M3 collection read-only check)
        if payload.shelter_request_id:
            shelter_req = self.repo.get_shelter_request(payload.shelter_request_id)
            if shelter_req is not None:
                if shelter_req.get("shelter_id") != payload.shelter_id:
                    raise InventoryValidationError(
                        message="shelter_request_id does not belong to the specified shelter.",
                        code="REQUEST_SHELTER_MISMATCH",
                    )
                if shelter_req.get("item_type") != lot["item_type"]:
                    raise InventoryValidationError(
                        message="Reservation item_type does not match the shelter request item_type.",
                        code="REQUEST_ITEM_TYPE_MISMATCH",
                    )

        now = utc_now()
        res_doc = {
            "_id": new_id(RESERVATION_ID_PREFIX),
            "lot_id": lot["_id"],
            "donor_id": donor_id,
            "shelter_id": payload.shelter_id,
            "shelter_request_id": payload.shelter_request_id,
            "item_type": lot["item_type"],
            "reserved_qty": payload.quantity,
            "dispatched_qty": 0,
            "released_qty": 0,
            "status": ReservationStatus.ACTIVE.value,
            "over_allocated_warning": False,
            "notes": payload.notes.strip() if payload.notes else None,
            "idempotency_key": idempotency_key,
            "idempotency_request_hash": req_hash,
            "cancelled_reason": None,
            "cancel_idempotency_key": None,
            "cancel_request_hash": None,
            "dispatched_at": None,
            "cancelled_at": None,
            "ledger_entry_number": None,
            "created_at": now,
            "updated_at": now,
        }

        def _op(session: Any) -> tuple[dict[str, Any], dict[str, Any] | None, int | None]:
            # Atomic conditional update prevents double-promising/overselling!
            updated_lot = self.repo.atomic_reserve_stock(
                lot["_id"], payload.quantity, now, session=session
            )
            if updated_lot is None:
                latest_lot = self.repo.get_lot(lot["_id"], session=session) or lot
                raise InsufficientStockError(
                    lot_id=lot["_id"],
                    available_qty=latest_lot["available_qty"],
                    requested_qty=payload.quantity,
                )
            self._assert_lot_balanced(updated_lot)

            try:
                self.repo.insert_reservation(res_doc, session=session)
            except Exception:
                # Compensating rollback in standalone mode (session is None)
                if session is None:
                    self.repo.atomic_release_reserved_stock(
                        lot["_id"], payload.quantity, utc_now()
                    )
                raise

            if payload.shelter_request_id:
                self.request_service.sync_request_counters(
                    session,
                    payload.shelter_request_id,
                    delta_reserved=payload.quantity,
                )

            ledger_entry = self.ledger_service.append_event(
                session,
                event_type="STOCK_RESERVED",
                actor_user_id=current_user.user_id,
                actor_role=current_user.role,
                lot_id=lot["_id"],
                shelter_id=payload.shelter_id,
                donor_id=donor_id,
                reservation_id=res_doc["_id"],
                qty_deltas={"available": -payload.quantity, "reserved": payload.quantity},
                metadata={
                    "item_type": lot["item_type"],
                    "shelter_request_id": payload.shelter_request_id,
                    "reserved_qty": payload.quantity,
                },
                correlation_id=correlation_id,
            )
            entry_num = ledger_entry.get("entry_number") if isinstance(ledger_entry, dict) else None
            if entry_num is not None:
                self.repo.set_reservation_ledger_entry_number(
                    res_doc["_id"], entry_num, session=session
                )
                res_doc["ledger_entry_number"] = entry_num
            return res_doc, updated_lot, entry_num

        try:
            created_res, updated_lot, entry_num = run_with_optional_transaction(self.repo.db, _op)[0]
        except DuplicateKeyError:
            replayed = self.repo.get_reservation_by_idempotency_key(idempotency_key)
            if replayed and replayed.get("idempotency_request_hash") == req_hash:
                latest_lot = self.repo.get_lot(replayed["lot_id"])
                return self._to_reservation_response(replayed, lot=latest_lot, replayed=True)
            raise IdempotencyConflictError(idempotency_key)

        logger.info(
            "Stock reserved atomically",
            extra={
                "reservation_id": created_res["_id"],
                "lot_id": lot["_id"],
                "shelter_id": payload.shelter_id,
                "quantity": payload.quantity,
                "correlation_id": correlation_id,
            },
        )
        return self._to_reservation_response(
            created_res, lot=updated_lot, ledger_entry_number=entry_num
        )

    def list_reservations(
        self,
        current_user: CurrentUser,
        *,
        status: str | None = None,
        lot_id: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[ReservationResponse]:
        query: dict[str, Any] = {}
        if current_user.role == UserRole.DONOR.value:
            query["donor_id"] = self._require_donor_profile(current_user)
        elif current_user.role == UserRole.SHELTER.value:
            if not current_user.profile_id:
                raise InventoryForbiddenError(code="SHELTER_PROFILE_REQUIRED")
            query["shelter_id"] = current_user.profile_id
        elif current_user.role != UserRole.ADMIN.value:
            raise InventoryForbiddenError()

        if status:
            query["status"] = status
        if lot_id:
            query["lot_id"] = lot_id

        docs, total = self.repo.list_reservations(query, page=page, page_size=page_size)
        return PaginatedResponse(
            items=[self._to_reservation_response(doc) for doc in docs],
            page=page,
            page_size=page_size,
            total=total,
            has_next=(page * page_size) < total,
        )

    def get_reservation(
        self, current_user: CurrentUser, reservation_id: str
    ) -> ReservationResponse:
        doc = self.repo.get_reservation(reservation_id)
        if not doc:
            raise InventoryNotFoundError(
                message="Reservation not found.",
                code="RESERVATION_NOT_FOUND",
                details={"reservation_id": reservation_id},
            )
        if current_user.role == UserRole.DONOR.value:
            if doc["donor_id"] != self._require_donor_profile(current_user):
                raise InventoryForbiddenError()
        elif current_user.role == UserRole.SHELTER.value:
            if doc["shelter_id"] != current_user.profile_id:
                raise InventoryForbiddenError()
        elif current_user.role != UserRole.ADMIN.value:
            raise InventoryForbiddenError()

        lot = self.repo.get_lot(doc["lot_id"])
        return self._to_reservation_response(doc, lot=lot)

    def cancel_reservation(
        self,
        current_user: CurrentUser,
        reservation_id: str,
        payload: ReservationCancelRequest,
        *,
        idempotency_key: str,
        correlation_id: str | None = None,
    ) -> ReservationResponse:
        existing = self.repo.get_reservation(reservation_id)
        if not existing:
            raise InventoryNotFoundError(
                message="Reservation not found.",
                code="RESERVATION_NOT_FOUND",
                details={"reservation_id": reservation_id},
            )
        if current_user.role == UserRole.DONOR.value:
            if existing["donor_id"] != self._require_donor_profile(current_user):
                raise InventoryForbiddenError(
                    message="You can only cancel your own reservations."
                )
        elif current_user.role != UserRole.ADMIN.value:
            raise InventoryForbiddenError()

        req_hash = compute_request_hash(
            {
                "reservation_id": reservation_id,
                "action": "cancel",
                "reason": payload.reason,
            }
        )

        # Idempotent replay of an already-cancelled reservation
        if existing.get("cancel_idempotency_key") == idempotency_key:
            if existing.get("cancel_request_hash") != req_hash:
                raise IdempotencyConflictError(idempotency_key)
            lot = self.repo.get_lot(existing["lot_id"])
            return self._to_reservation_response(
                existing,
                lot=lot,
                ledger_entry_number=existing.get("cancel_ledger_entry_number"),
                replayed=True,
            )

        if existing["status"] != ReservationStatus.ACTIVE.value:
            raise InvalidStateTransitionError(
                message=f"Only ACTIVE reservations can be cancelled (current: {existing['status']}).",
                details={"reservation_id": reservation_id, "status": existing["status"]},
            )

        now = utc_now()
        qty = existing["reserved_qty"]

        def _op(session: Any) -> tuple[dict[str, Any], dict[str, Any] | None, int | None]:
            cancelled = self.repo.atomic_cancel_reservation(
                reservation_id,
                reason=payload.reason,
                released_qty=qty,
                cancel_idempotency_key=idempotency_key,
                cancel_request_hash=req_hash,
                now=now,
                session=session,
            )
            if cancelled is None:
                latest = self.repo.get_reservation(reservation_id, session=session) or existing
                if latest.get("cancel_idempotency_key") == idempotency_key:
                    if latest.get("cancel_request_hash") != req_hash:
                        raise IdempotencyConflictError(idempotency_key)
                    lot_snap = self.repo.get_lot(latest["lot_id"], session=session)
                    return latest, lot_snap, latest.get("cancel_ledger_entry_number")
                raise InvalidStateTransitionError(
                    message=f"Reservation cannot be cancelled from status {latest['status']}."
                )

            updated_lot = self.repo.atomic_release_reserved_stock(
                existing["lot_id"], qty, now, session=session
            )
            if updated_lot is None:
                raise BalanceInvariantViolationError(
                    message=f"Lot {existing['lot_id']} lacked reserved stock {qty} during cancellation."
                )
            self._assert_lot_balanced(updated_lot)

            if existing.get("shelter_request_id"):
                self.request_service.sync_request_counters(
                    session,
                    existing["shelter_request_id"],
                    delta_reserved=-qty,
                )

            ledger_entry = self.ledger_service.append_event(
                session,
                event_type="RESERVATION_RELEASED",
                actor_user_id=current_user.user_id,
                actor_role=current_user.role,
                lot_id=existing["lot_id"],
                shelter_id=existing["shelter_id"],
                donor_id=existing["donor_id"],
                reservation_id=reservation_id,
                qty_deltas={"reserved": -qty, "available": qty},
                metadata={"reason": payload.reason, "released_qty": qty},
                correlation_id=correlation_id,
            )
            entry_num = ledger_entry.get("entry_number") if isinstance(ledger_entry, dict) else None
            if entry_num is not None:
                self.repo.set_reservation_ledger_entry_number(
                    reservation_id, entry_num, cancel=True, session=session
                )
            return cancelled, updated_lot, entry_num

        cancelled_res, updated_lot, entry_num = run_with_optional_transaction(self.repo.db, _op)[0]
        logger.info(
            "Reservation cancelled and stock released",
            extra={
                "reservation_id": reservation_id,
                "lot_id": existing["lot_id"],
                "released_qty": qty,
                "correlation_id": correlation_id,
            },
        )
        return self._to_reservation_response(
            cancelled_res, lot=updated_lot, ledger_entry_number=entry_num
        )

    # ------------------------------------------------------------------
    # Cross-Module Service Contracts (for Member 3 & Member 4)
    # ------------------------------------------------------------------

    def has_active_reservation(self, requirement_id: str) -> bool:
        """Return True iff an ACTIVE reservation references `requirement_id`.

        Used by Member 3's `ReservationCheckPort` before closing a requirement.
        """
        if not isinstance(requirement_id, str) or not requirement_id.strip():
            raise InventoryValidationError(
                message="requirement_id must be a non-empty string.",
                code="INVALID_REQUIREMENT_ID",
            )
        normalized_id = requirement_id.strip()
        exists = self.repo.has_active_reservation_for_request(normalized_id)
        logger.info(
            "Checked active reservations for shelter requirement",
            extra={
                "requirement_id": normalized_id,
                "has_active_reservation": exists,
            },
        )
        return exists

    def apply_dispatch_transition(
        self,
        session: Any,
        lot_id: str,
        reserved_qty: int,
        dispatched_qty: int,
    ) -> dict[str, Any]:
        """Atomically move reserved -> in_transit and release undispatched qty to available."""
        if reserved_qty < 1 or dispatched_qty < 1 or dispatched_qty > reserved_qty:
            raise InventoryValidationError(
                message="Invalid dispatch quantities: require 1 <= dispatched_qty <= reserved_qty.",
                details={"reserved_qty": reserved_qty, "dispatched_qty": dispatched_qty},
            )
        now = utc_now()
        updated_lot = self.repo.atomic_apply_dispatch_transition(
            lot_id, reserved_qty, dispatched_qty, now, session=session
        )
        if updated_lot is None:
            latest = self.repo.get_lot(lot_id, session=session)
            if not latest:
                raise InventoryNotFoundError(code="LOT_NOT_FOUND", details={"lot_id": lot_id})
            raise InsufficientStockError(
                lot_id=lot_id,
                field_name="reserved_qty",
                available_qty=latest["reserved_qty"],
                requested_qty=reserved_qty,
            )
        updated_lot = self.repo.set_lot_status_if_changed(updated_lot, now, session=session)
        self._assert_lot_balanced(updated_lot)
        return {
            "lot_id": lot_id,
            "reserved_qty_released": reserved_qty,
            "dispatched_qty": dispatched_qty,
            "returned_to_available_qty": reserved_qty - dispatched_qty,
            "lot_snapshot": updated_lot,
        }

    def apply_custody_transition(
        self,
        session: Any,
        lot_id: str,
        deltas: dict[str, int],
    ) -> dict[str, Any]:
        """Atomically apply zero-sum 7-state custody deltas enforcing non-negative balance."""
        if not deltas:
            raise InventoryValidationError("deltas must not be empty.")

        normalized: dict[str, int] = {}
        for key, value in deltas.items():
            field = SHORT_STATE_TO_FIELD.get(key)
            if field is None:
                raise InventoryValidationError(
                    message=f"Unknown inventory state key: '{key}'.",
                    details={"allowed_keys": sorted(SHORT_STATE_TO_FIELD.keys())},
                )
            if not isinstance(value, int) or isinstance(value, bool):
                raise InventoryValidationError(f"Delta for '{key}' must be an integer.")
            normalized[field] = normalized.get(field, 0) + value

        delta_sum = sum(normalized.values())
        if delta_sum != 0:
            raise BalanceInvariantViolationError(
                message=f"Custody transition deltas must sum to 0 (got {delta_sum}).",
                details={"deltas": normalized, "sum": delta_sum},
            )

        now = utc_now()
        updated_lot = self.repo.atomic_apply_deltas(lot_id, normalized, now, session=session)
        if updated_lot is None:
            latest = self.repo.get_lot(lot_id, session=session)
            if not latest:
                raise InventoryNotFoundError(code="LOT_NOT_FOUND", details={"lot_id": lot_id})
            raise InsufficientStockError(
                lot_id=lot_id,
                field_name="custody_source",
                available_qty=0,
                requested_qty=0,
            )
        updated_lot = self.repo.set_lot_status_if_changed(updated_lot, now, session=session)
        self._assert_lot_balanced(updated_lot)
        return updated_lot
