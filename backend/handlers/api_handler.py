"""AWS Lambda HTTP API handler wrapping the FastAPI app via Mangum + Powertools (Member 4)."""

from __future__ import annotations

import logging
from typing import Any

try:
    from aws_lambda_powertools import Logger

    logger = Logger(service="blanket-run-api")
except ImportError:  # pragma: no cover
    logger = logging.getLogger("blanket-run-api")

_mangum_handler: Any = None


def _get_mangum_handler() -> Any:
    global _mangum_handler
    if _mangum_handler is None:
        from mangum import Mangum
        from app.main import app

        _mangum_handler = Mangum(app, lifespan="off")
    return _mangum_handler


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Entry point referenced by AWS SAM `template.yaml` for API Gateway HTTP API."""
    if hasattr(logger, "append_keys") and context is not None:
        logger.append_keys(aws_request_id=getattr(context, "aws_request_id", None))
    logger.info("Invoking FastAPI ASGI app via Mangum")
    asgi_handler = _get_mangum_handler()
    return asgi_handler(event, context)
