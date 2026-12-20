"""Scheduled / CLI-runnable 24-hour SLA Overdue Monitor Job (Member 4).

Run locally:
    python -m app.jobs.sla_monitor

SAFETY RULE: Flags overdue notifications ONLY — never auto-confirms handovers or moves stock.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from app.modules.custody_ledger.repository import CustodyRepository
from app.modules.custody_ledger.sla_monitor import run_sla_monitor


def run_sla_monitor_job(db: Any | None = None, *, clock=None) -> dict[str, Any]:
    """Scan handovers exceeding 24h shelter count or donor acknowledgement deadlines."""
    if db is None:
        from app.core.database import get_db

        db = get_db()

    custody_repo = CustodyRepository(db)
    kwargs: dict[str, Any] = {"custody_repo": custody_repo}
    if clock is not None:
        kwargs["clock"] = clock
    return run_sla_monitor(**kwargs)


def main() -> int:
    report = run_sla_monitor_job()
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
