"""Shared AWS Lambda Powertools Logger singleton for local & Lambda runtimes."""

from __future__ import annotations

import os
from functools import lru_cache

from aws_lambda_powertools import Logger


@lru_cache
def get_logger(service: str | None = None) -> Logger:
    resolved_service = service or os.getenv("POWERTOOLS_SERVICE_NAME", "blanket-run-api")
    level = os.getenv("LOG_LEVEL", "INFO")
    return Logger(service=resolved_service, level=level)


logger = get_logger()
