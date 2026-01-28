"""Compatibility wrapper(s) for request logging.

Some projects import middleware from utils/*; keep a thin adapter that re-exports
logger.middleware.LoggingMiddleware.
"""

from __future__ import annotations

from logger.middleware import LoggingMiddleware  # noqa: F401


# Placeholder for Prometheus/metrics integration if needed later.
class PrometheusLoggingMiddleware(LoggingMiddleware):
    """Alias of LoggingMiddleware (extend with metrics emission if desired)."""

    pass
