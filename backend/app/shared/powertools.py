"""Re-export the single shared AWS Lambda Powertools logger singleton."""

from app.core.powertools import logger

__all__ = ["logger"]
