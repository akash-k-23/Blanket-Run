"""AWS Lambda EventBridge handler for 24h SLA Overdue Monitor (Member 4)."""

from __future__ import annotations

import logging
from typing import Any

from app.jobs.sla_monitor import run_sla_monitor_job

try:
    from aws_lambda_powertools import Logger, Metrics
    from aws_lambda_powertools.metrics import MetricUnit

    logger = Logger(service="blanket-run-sla-monitor")
    metrics = Metrics(namespace="BlanketRun/CustodyLedger", service="blanket-run-sla-monitor")
except ImportError:  # pragma: no cover
    logger = logging.getLogger("blanket-run-sla-monitor")
    metrics = None
    MetricUnit = None


def handler(event: dict[str, Any] | None, context: Any | None, *, db: Any | None = None) -> dict[str, Any]:
    """Thin EventBridge handler calling `run_sla_monitor_job` (never auto-confirms!)."""
    logger.info("Starting 24h SLA overdue monitor job")
    report = run_sla_monitor_job(db=db)

    if metrics is not None and MetricUnit is not None:
        metrics.add_metric(
            name="ShelterCountSLAOverdue",
            unit=MetricUnit.Count,
            value=len(report.get("shelter_newly_flagged", [])),
        )
        metrics.add_metric(
            name="DonorAckSLAOverdue",
            unit=MetricUnit.Count,
            value=len(report.get("donor_newly_flagged", [])),
        )
        metrics.flush_metrics()

    return {
        "statusCode": 200,
        "body": report,
    }
