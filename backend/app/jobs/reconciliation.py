"""Scheduled / CLI-runnable Reconciliation Job (Member 4).

Run locally:
    python -m app.jobs.reconciliation

GOLDEN RULE: Reports discrepancies ONLY — never auto-repairs inventory or ledger entries.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from app.modules.custody_ledger.reconciliation import run_reconciliation
from app.modules.custody_ledger.repository import CustodyRepository, LedgerRepository
from app.modules.custody_ledger.service import LedgerService


def run_reconciliation_job(
    db: Any | None = None,
    *,
    clock=None,
    correlation_id: str | None = None,
    emit_ledger_event: bool = True,
) -> dict[str, Any]:
    """Execute the 4-check reconciliation audit against the provided (or default) DB."""
    if db is None:
        from app.core.database import get_db

        db = get_db()

    custody_repo = CustodyRepository(db)
    ledger_repo = LedgerRepository(db)
    ledger_service = LedgerService(ledger_repo) if clock is None else LedgerService(ledger_repo, clock=clock)

    kwargs: dict[str, Any] = {
        "custody_repo": custody_repo,
        "ledger_repo": ledger_repo,
        "ledger_service": ledger_service,
        "correlation_id": correlation_id,
        "emit_ledger_event": emit_ledger_event,
    }
    if clock is not None:
        kwargs["clock"] = clock
    return run_reconciliation(**kwargs)


def main() -> int:
    report = run_reconciliation_job()
    print(json.dumps(report, indent=2, default=str))
    return 0 if report["status"] == "HEALTHY" else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
