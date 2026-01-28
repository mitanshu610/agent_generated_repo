"""Structured logging configuration.

Production defaults:
- JSON logs to stdout
- structlog with contextvars for request-scoped correlation IDs

Env vars:
- LOG_LEVEL (default: INFO)
- LOG_DEBUG (default: false)
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Any

import structlog


def _truthy(value: str | None) -> bool:
    if value is None:
        return False
    return value.strip().lower() in {"1", "true", "t", "yes", "y", "on"}


def configure_logging(debug: bool | None = None, log_level: str | None = None) -> None:
    """Configure structured logging (standard logging + structlog).

    Args:
        debug: Enable debug console rendering.
        log_level: Log level override.
    """
    if debug is None:
        debug = _truthy(os.getenv("LOG_DEBUG"))

    resolved_level = (log_level or os.getenv("LOG_LEVEL") or "INFO").upper()
    numeric_level = getattr(logging, resolved_level, logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=numeric_level,
    )

    # JSON in prod; pretty console in debug
    renderer = structlog.dev.ConsoleRenderer() if debug else structlog.processors.JSONRenderer()

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.TimeStamper(fmt="iso"),
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(numeric_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> Any:
    """Get a structured logger."""
    return structlog.get_logger(name) if name else structlog.get_logger()
