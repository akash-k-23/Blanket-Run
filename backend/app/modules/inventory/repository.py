"""MongoDB repository and index definitions for Member 2 (Donation & Inventory)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.client_session import ClientSession
from pymongo.database import Database

from app.modules.inventory.constants import (
    COLLECTION_POINTS_COLLECTION,
    INVENTORY_LOTS_COLLECTION,
    INVENTORY_STATE_FIELDS,
    RESERVATIONS_COLLECTION,
    SHELTER_REQUESTS_COLLECTION,
    LotStatus,
    ReservationStatus,
    compute_lot_status,
)


def ensure_indexes(db: Database) -> None:
    """Register all Member 2 MongoDB indexes (idempotent)."""
    cp = db[COLLECTION_POINTS_COLLECTION]
    cp.create_index([("donor_id", ASCENDING), ("is_active", ASCENDING)], name="idx_cp_donor_active")
    cp.create_index([("city", ASCENDING), ("is_active", ASCENDING)], name="idx_cp_city_active")

    lots = db[INVENTORY_LOTS_COLLECTION]
    lots.create_index(
        [("donor_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="idx_lots_donor_status_created",
    )
    lots.create_index(
        [("item_type", ASCENDING), ("available_qty", ASCENDING), ("status", ASCENDING)],
        name="idx_lots_type_avail_status",
    )
    lots.create_index([("collection_point_id", ASCENDING)], name="idx_lots_cp")
    lots.create_index(
        [("idempotency_key", ASCENDING)],
        name="uniq_lots_idempotency_key",
        unique=True,
        sparse=True,
    )

    res = db[RESERVATIONS_COLLECTION]
    res.create_index(
        [("idempotency_key", ASCENDING)],
        name="uniq_reservations_idempotency_key",
        unique=True,
    )
    res.create_index([("lot_id", ASCENDING), ("status", ASCENDING)], name="idx_res_lot_status")
    res.create_index(
        [("donor_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="idx_res_donor_status_created",
    )
    res.create_index([("shelter_id", ASCENDING), ("status", ASCENDING)], name="idx_res_shelter_status")
    res.create_index([("shelter_request_id", ASCENDING)], name="idx_res_request")
    res.create_index(
        [("shelter_request_id", ASCENDING), ("status", ASCENDING)],
        name="idx_res_request_status",
    )


class InventoryRepository:
    """PyMongo data access layer strictly for Member 2 collections."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self.collection_points = db[COLLECTION_POINTS_COLLECTION]
        self.lots = db[INVENTORY_LOTS_COLLECTION]
        self.reservations = db[RESERVATIONS_COLLECTION]
        self.shelter_requests = db[SHELTER_REQUESTS_COLLECTION]

    # ------------------------------------------------------------------
    # Collection Points
    # ------------------------------------------------------------------

    def insert_collection_point(
        self, doc: dict[str, Any], *, session: ClientSession | None = None
    ) -> dict[str, Any]:
        self.collection_points.insert_one(doc, session=session)
        return doc

    def get_collection_point(
        self, cp_id: str, *, session: ClientSession | None = None
    ) -> dict[str, Any] | None:
        return self.collection_points.find_one({"_id": cp_id}, session=session)

    def list_collection_points(
        self,
        query: dict[str, Any],
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        total = self.collection_points.count_documents(query)
        cursor = (
            self.collection_points.find(query)
            .sort("created_at", DESCENDING)
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        return list(cursor), total

    def update_collection_point(
        self, cp_id: str, updates: dict[str, Any], *, session: ClientSession | None = None
    ) -> dict[str, Any] | None:
        return self.collection_points.find_one_and_update(
            {"_id": cp_id},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    def has_active_stock_at_collection_point(
        self, cp_id: str, *, session: ClientSession | None = None
    ) -> bool:
        doc = self.lots.find_one(
            {
                "collection_point_id": cp_id,
                "$or": [
                    {"reserved_qty": {"$gt": 0}},
                    {"in_transit_qty": {"$gt": 0}},
                ],
            },
            {"_id": 1},
            session=session,
        )
        return doc is not None

    # ------------------------------------------------------------------
    # Inventory Lots
    # ------------------------------------------------------------------

    def get_lot_by_idempotency_key(
        self, idempotency_key: str, *, session: ClientSession | None = None
    ) -> dict[str, Any] | None:
        return self.lots.find_one({"idempotency_key": idempotency_key}, session=session)

    def insert_lot(
        self, doc: dict[str, Any], *, session: ClientSession | None = None
    ) -> dict[str, Any]:
        self.lots.insert_one(doc, session=session)
        return doc

    def get_lot(
        self, lot_id: str, *, session: ClientSession | None = None
    ) -> dict[str, Any] | None:
        return self.lots.find_one({"_id": lot_id}, session=session)

    def list_lots(
        self,
        query: dict[str, Any],
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        total = self.lots.count_documents(query)
        cursor = (
            self.lots.find(query)
            .sort("created_at", DESCENDING)
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        return list(cursor), total

    def get_collection_point_names(self, cp_ids: list[str]) -> dict[str, str]:
        if not cp_ids:
            return {}
        cursor = self.collection_points.find({"_id": {"$in": list(set(cp_ids))}}, {"name": 1})
        return {doc["_id"]: doc["name"] for doc in cursor}

    def set_lot_status_if_changed(
        self, lot: dict[str, Any], now: datetime, *, session: ClientSession | None = None
    ) -> dict[str, Any]:
        desired = compute_lot_status(lot)
        if lot.get("status") == desired:
            return lot
        updated = self.lots.find_one_and_update(
            {"_id": lot["_id"]},
            {"$set": {"status": desired, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        return updated or lot

    def atomic_reserve_stock(
        self,
        lot_id: str,
        qty: int,
        now: datetime,
        *,
        session: ClientSession | None = None,
    ) -> dict[str, Any] | None:
        """Atomically move `qty` from `available_qty` -> `reserved_qty` if sufficient stock."""
        return self.lots.find_one_and_update(
            filter={
                "_id": lot_id,
                "available_qty": {"$gte": qty},
            },
            update={
                "$inc": {
                    "available_qty": -qty,
                    "reserved_qty": qty,
                    "version": 1,
                },
                "$set": {"updated_at": now},
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    def atomic_release_reserved_stock(
        self,
        lot_id: str,
        qty: int,
        now: datetime,
        *,
        session: ClientSession | None = None,
    ) -> dict[str, Any] | None:
        """Atomically move `qty` from `reserved_qty` -> `available_qty`."""
        return self.lots.find_one_and_update(
            filter={
                "_id": lot_id,
                "reserved_qty": {"$gte": qty},
            },
            update={
                "$inc": {
                    "reserved_qty": -qty,
                    "available_qty": qty,
                    "version": 1,
                },
                "$set": {
                    "status": LotStatus.OPEN.value,
                    "updated_at": now,
                },
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    def atomic_withdraw_stock(
        self,
        lot_id: str,
        qty: int,
        idempotency_entry: dict[str, Any],
        now: datetime,
        *,
        session: ClientSession | None = None,
    ) -> dict[str, Any] | None:
        """Atomically withdraw `qty` from `available_qty` -> `withdrawn_qty` with embedded idempotency."""
        key = idempotency_entry["idempotency_key"]
        return self.lots.find_one_and_update(
            filter={
                "_id": lot_id,
                "available_qty": {"$gte": qty},
                "withdraw_history.idempotency_key": {"$ne": key},
            },
            update={
                "$inc": {
                    "available_qty": -qty,
                    "withdrawn_qty": qty,
                    "version": 1,
                },
                "$push": {"withdraw_history": idempotency_entry},
                "$set": {"updated_at": now},
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    def atomic_apply_dispatch_transition(
        self,
        lot_id: str,
        reserved_qty: int,
        dispatched_qty: int,
        now: datetime,
        *,
        session: ClientSession | None = None,
    ) -> dict[str, Any] | None:
        """Atomic transition for Member 4 dispatch: reserved -> in_transit (+ undispatched -> available)."""
        undispatched = reserved_qty - dispatched_qty
        return self.lots.find_one_and_update(
            filter={
                "_id": lot_id,
                "reserved_qty": {"$gte": reserved_qty},
            },
            update={
                "$inc": {
                    "reserved_qty": -reserved_qty,
                    "in_transit_qty": dispatched_qty,
                    "available_qty": undispatched,
                    "version": 1,
                },
                "$set": {"updated_at": now},
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    def atomic_apply_deltas(
        self,
        lot_id: str,
        field_deltas: dict[str, int],
        now: datetime,
        *,
        session: ClientSession | None = None,
    ) -> dict[str, Any] | None:
        """Atomic non-negative delta update for Member 4 custody/investigation transitions."""
        filt: dict[str, Any] = {"_id": lot_id}
        inc_doc: dict[str, int] = {"version": 1}

        for field_name, delta in field_deltas.items():
            if delta == 0:
                continue
            if delta < 0:
                filt[field_name] = {"$gte": abs(delta)}
            inc_doc[field_name] = delta

        return self.lots.find_one_and_update(
            filter=filt,
            update={
                "$inc": inc_doc,
                "$set": {"updated_at": now},
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    def aggregate_summary(self, query: dict[str, Any]) -> dict[str, int]:
        pipeline = [
            {"$match": query},
            {
                "$group": {
                    "_id": None,
                    "lot_count": {"$sum": 1},
                    "open_lot_count": {
                        "$sum": {"$cond": [{"$eq": ["$status", LotStatus.OPEN.value]}, 1, 0]}
                    },
                    "closed_lot_count": {
                        "$sum": {"$cond": [{"$eq": ["$status", LotStatus.CLOSED.value]}, 1, 0]}
                    },
                    "total_registered_qty": {"$sum": "$total_registered_qty"},
                    **{field: {"$sum": f"${field}"} for field in INVENTORY_STATE_FIELDS},
                }
            },
        ]
        results = list(self.lots.aggregate(pipeline))
        if not results:
            return {
                "lot_count": 0,
                "open_lot_count": 0,
                "closed_lot_count": 0,
                "total_registered_qty": 0,
                **{field: 0 for field in INVENTORY_STATE_FIELDS},
            }
        row = results[0]
        row.pop("_id", None)
        return {k: int(v) for k, v in row.items()}

    # ------------------------------------------------------------------
    # Reservations
    # ------------------------------------------------------------------

    def get_reservation_by_idempotency_key(
        self, idempotency_key: str, *, session: ClientSession | None = None
    ) -> dict[str, Any] | None:
        return self.reservations.find_one({"idempotency_key": idempotency_key}, session=session)

    def insert_reservation(
        self, doc: dict[str, Any], *, session: ClientSession | None = None
    ) -> dict[str, Any]:
        self.reservations.insert_one(doc, session=session)
        return doc

    def get_reservation(
        self, reservation_id: str, *, session: ClientSession | None = None
    ) -> dict[str, Any] | None:
        return self.reservations.find_one({"_id": reservation_id}, session=session)

    def has_active_reservation_for_request(
        self, requirement_id: str, *, session: ClientSession | None = None
    ) -> bool:
        """Return True iff an ACTIVE reservation references `requirement_id`."""
        doc = self.reservations.find_one(
            {
                "shelter_request_id": requirement_id,
                "status": ReservationStatus.ACTIVE.value,
            },
            {"_id": 1},
            session=session,
        )
        return doc is not None

    def list_reservations(
        self,
        query: dict[str, Any],
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        total = self.reservations.count_documents(query)
        cursor = (
            self.reservations.find(query)
            .sort("created_at", DESCENDING)
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        return list(cursor), total

    def atomic_cancel_reservation(
        self,
        reservation_id: str,
        *,
        reason: str,
        released_qty: int,
        cancel_idempotency_key: str,
        cancel_request_hash: str,
        now: datetime,
        session: ClientSession | None = None,
    ) -> dict[str, Any] | None:
        return self.reservations.find_one_and_update(
            filter={
                "_id": reservation_id,
                "status": ReservationStatus.ACTIVE.value,
            },
            update={
                "$set": {
                    "status": ReservationStatus.CANCELLED.value,
                    "released_qty": released_qty,
                    "cancelled_reason": reason,
                    "cancel_idempotency_key": cancel_idempotency_key,
                    "cancel_request_hash": cancel_request_hash,
                    "cancelled_at": now,
                    "updated_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    def set_lot_ledger_entry_number(
        self, lot_id: str, entry_number: int, *, session: ClientSession | None = None
    ) -> None:
        self.lots.update_one(
            {"_id": lot_id},
            {"$set": {"ledger_entry_number": entry_number}},
            session=session,
        )

    def set_reservation_ledger_entry_number(
        self,
        reservation_id: str,
        entry_number: int,
        *,
        cancel: bool = False,
        session: ClientSession | None = None,
    ) -> None:
        field = "cancel_ledger_entry_number" if cancel else "ledger_entry_number"
        self.reservations.update_one(
            {"_id": reservation_id},
            {"$set": {field: entry_number}},
            session=session,
        )

    # ------------------------------------------------------------------
    # Optional Shelter Request Validation (Read-only lookup; owned by M3)
    # ------------------------------------------------------------------

    def get_shelter_request(
        self, request_id: str, *, session: ClientSession | None = None
    ) -> dict[str, Any] | None:
        doc = self.shelter_requests.find_one({"_id": request_id}, session=session)
        if doc is not None:
            return doc

        # Fallback read against Member 3's `shelter_requirements` collection (supports ObjectId or str ID)
        req_col = self.db["shelter_requirements"]
        lookup_ids: list[Any] = [request_id]
        try:
            from bson import ObjectId

            if ObjectId.is_valid(request_id):
                lookup_ids.append(ObjectId(request_id))
        except Exception:
            pass
        for candidate in lookup_ids:
            req_doc = req_col.find_one({"_id": candidate}, session=session)
            if req_doc is not None:
                category = str(req_doc.get("category", "")).upper()
                return {
                    "_id": str(req_doc["_id"]),
                    "shelter_id": req_doc.get("shelter_id"),
                    "item_type": category,
                    "status": req_doc.get("status"),
                }
        return None
