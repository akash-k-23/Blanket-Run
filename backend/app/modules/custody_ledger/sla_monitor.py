"""24-hour SLA overdue monitor for Member 4.

CRITICAL SAFETY RULE (architecture/07_HANDOVER_AND_OTP_WORKFLOW.md):
This monitor ONLY flags overdue notifications and emits structured warnings/metrics.
It NEVER auto-confirms handovers and NEVER moves inventory.
"""

from __future__ import annotations

import logging
from typing import Any

from app.modules.custody_ledger.constants import utc_iso_z, utc_now
from app.modules.custody_ledger.repository import CustodyRepository

logger = logging.getLogger("blanket-run-sla-monitor")


def run_sla_monitor(
    *,
    custody_repo: CustodyRepository,
    clock=utc_now,
) -> dict[str, Any]:
    """Identify handovers past their 24h shelter count or donor ack SLA deadline."""
    now = clock()

    shelter_overdue_docs = custody_repo.find_overdue_shelter_handovers(now)
    donor_overdue_docs = custody_repo.find_overdue_donor_handovers(now)

    shelter_newly_flagged: list[str] = []
    for doc in shelter_overdue_docs:
        if doc.get("sla_shelter_overdue_notified_at") is None:
            updated = custody_repo.mark_shelter_sla_notified(str(doc["_id"]), now)
            if updated is not None:
                shelter_newly_flagged.append(str(doc["_id"]))
                logger.warning(
                    "ShelterCountSLAOverdue handover_id=%s lot_id=%s due_at=%s (NO auto-confirm)",
                    doc["_id"],
                    doc.get("lot_id"),
                    doc.get("sla_shelter_due_at"),
                )

    donor_newly_flagged: list[str] = []
    for doc in donor_overdue_docs:
        if doc.get("sla_donor_overdue_notified_at") is None:
            updated = custody_repo.mark_donor_sla_notified(str(doc["_id"]), now)
            if updated is not None:
                donor_newly_flagged.append(str(doc["_id"]))
                logger.warning(
                    "DonorAckSLAOverdue handover_id=%s lot_id=%s due_at=%s (NO auto-confirm)",
                    doc["_id"],
                    doc.get("lot_id"),
                    doc.get("sla_donor_due_at"),
                )

    return {
        "checked_at": utc_iso_z(now),
        "shelter_overdue_total": len(shelter_overdue_docs),
        "shelter_newly_flagged": shelter_newly_flagged,
        "donor_overdue_total": len(donor_overdue_docs),
        "donor_newly_flagged": donor_newly_flagged,
        "auto_confirmed_count": 0,
    }
