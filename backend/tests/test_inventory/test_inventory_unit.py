"""Unit tests for inventory balance invariants and Member 4 cross-module contracts."""

from __future__ import annotations

import pytest

from app.modules.inventory.constants import (
    LotStatus,
    compute_balance_sum,
    compute_lot_status,
    is_lot_balanced,
    utc_now,
)
from app.modules.inventory.errors import (
    BalanceInvariantViolationError,
    InsufficientStockError,
    InventoryValidationError,
)
from app.modules.inventory.repository import InventoryRepository
from app.modules.inventory.service import InventoryService


def test_balance_helpers_and_derived_status():
    lot = {
        "total_registered_qty": 50,
        "available_qty": 20,
        "reserved_qty": 10,
        "in_transit_qty": 15,
        "delivered_qty": 5,
        "unaccounted_qty": 0,
        "withdrawn_qty": 0,
        "lost_qty": 0,
    }
    assert compute_balance_sum(lot) == 50
    assert is_lot_balanced(lot) is True
    assert compute_lot_status(lot) == LotStatus.OPEN.value

    closed_lot = {
        "total_registered_qty": 50,
        "available_qty": 0,
        "reserved_qty": 0,
        "in_transit_qty": 0,
        "delivered_qty": 44,
        "unaccounted_qty": 0,
        "withdrawn_qty": 5,
        "lost_qty": 1,
    }
    assert is_lot_balanced(closed_lot) is True
    assert compute_lot_status(closed_lot) == LotStatus.CLOSED.value

    # Negative counter must fail balance check
    negative_lot = {**lot, "available_qty": -1, "reserved_qty": 31}
    assert is_lot_balanced(negative_lot) is False


def test_apply_dispatch_transition_full_and_partial(test_db):
    repo = InventoryRepository(test_db)
    service = InventoryService(repo)
    now = utc_now()
    repo.insert_lot(
        {
            "_id": "lot_m4_dispatch",
            "donor_id": "dnr_a",
            "collection_point_id": "cpt_1",
            "item_type": "BLANKET",
            "condition": "NEW",
            "total_registered_qty": 50,
            "available_qty": 32,
            "reserved_qty": 18,
            "in_transit_qty": 0,
            "delivered_qty": 0,
            "unaccounted_qty": 0,
            "withdrawn_qty": 0,
            "lost_qty": 0,
            "version": 1,
            "status": "OPEN",
            "created_at": now,
            "updated_at": now,
        }
    )

    # Partial dispatch: 15 of 18 reserved -> 3 return to available!
    result = service.apply_dispatch_transition(None, "lot_m4_dispatch", 18, 15)
    assert result["returned_to_available_qty"] == 3
    snap = result["lot_snapshot"]
    assert snap["available_qty"] == 35
    assert snap["reserved_qty"] == 0
    assert snap["in_transit_qty"] == 15
    assert is_lot_balanced(snap) is True

    # Invalid dispatch > reserved raises validation error
    with pytest.raises(InventoryValidationError):
        service.apply_dispatch_transition(None, "lot_m4_dispatch", 10, 12)


def test_apply_custody_transition_zero_sum_and_closing(test_db):
    repo = InventoryRepository(test_db)
    service = InventoryService(repo)
    now = utc_now()
    repo.insert_lot(
        {
            "_id": "lot_m4_custody",
            "donor_id": "dnr_a",
            "collection_point_id": "cpt_1",
            "item_type": "JACKET",
            "condition": "NEW",
            "total_registered_qty": 10,
            "available_qty": 0,
            "reserved_qty": 0,
            "in_transit_qty": 10,
            "delivered_qty": 0,
            "unaccounted_qty": 0,
            "withdrawn_qty": 0,
            "lost_qty": 0,
            "version": 2,
            "status": "OPEN",
            "created_at": now,
            "updated_at": now,
        }
    )

    # Reject non-zero-sum deltas
    with pytest.raises(BalanceInvariantViolationError):
        service.apply_custody_transition(None, "lot_m4_custody", {"in_transit": -5, "delivered": 4})

    # Reject over-drawing a state below zero
    with pytest.raises(InsufficientStockError):
        service.apply_custody_transition(None, "lot_m4_custody", {"in_transit": -11, "delivered": 11})

    # Agreed shortfall: 8 delivered, 2 unaccounted
    after_ack = service.apply_custody_transition(
        None,
        "lot_m4_custody",
        {"in_transit": -10, "delivered": 8, "unaccounted": 2},
    )
    assert after_ack["status"] == LotStatus.OPEN.value
    assert is_lot_balanced(after_ack)

    # Investigation resolves 1 found + 1 lost -> lot becomes CLOSED!
    closed = service.apply_custody_transition(
        None,
        "lot_m4_custody",
        {"unaccounted": -2, "delivered": 1, "lost": 1},
    )
    assert closed["delivered_qty"] == 9
    assert closed["lost_qty"] == 1
    assert closed["unaccounted_qty"] == 0
    assert closed["status"] == LotStatus.CLOSED.value
    assert is_lot_balanced(closed)
