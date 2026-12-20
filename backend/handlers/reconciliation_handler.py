"""AWS Lambda EventBridge handler for scheduled Ledger Reconciliation (Member 4)."""

from __future__ import annotations

import logging
from typing import Any

from app.jobs.reconciliation import run_reconciliation_job

try:
    from aws_lambda_powertools import Logger, Metrics
    from aws_lambda_powertools.metrics import MetricUnit

    logger = Logger(service="blanket-run-reconciliation")
    metrics = Metrics(namespace="BlanketRun/CustodyLedger", service="blanket-run-reconciliation")
except ImportError:  # pragma: no cover
    logger = logging.getLogger("blanket-run-reconciliation")
    metrics = None
    MetricUnit = None


def handler(event: dict[str, Any] | None, context: Any | None, *, db: Any | None = None) -> dict[str, Any]:
    """Thin EventBridge handler calling `run_reconciliation_job` (report-only, zero auto-repair)."""
    event = event or {}
    correlation_id = event.get("id") or getattr(context, "aws_request_id", None)
    logger.info("Starting scheduled reconciliation job")

    report = run_reconciliation_job(db=db, correlation_id=correlation_id)

    if metrics is not None and MetricUnit is not None:
        metrics.add_metric(
            name="ReconciliationMismatchCount",
            unit=MetricUnit.Count,
            value=len(report.get("discrepancies", [])),
        )
        metrics.flush_metrics()

    return {
        "statusCode": 200,
        "body": report,
    }
