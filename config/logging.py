# =============================================================================
# config/logging.py
# =============================================================================
"""
Production-grade structured logging using structlog.

CRITICAL: Always use structlog via this module. NEVER use stdlib logging directly.

Usage:
    from config.logging import get_logger
    logger = get_logger(__name__)
    logger.info("event_name", key="value")
"""
import logging
import sys
from contextvars import ContextVar
from typing import Any, Dict, Optional
import time

import structlog
from structlog.types import Processor

from config.settings import loaded_config


# =============================================================================
# Context Variables for Request Tracking
# =============================================================================

_request_context: ContextVar[Dict[str, Any]] = ContextVar(
    "request_context",
    default={}
)


def bind_request_context(**kwargs) -> None:
    """
    Bind request context for all subsequent log entries.

    Call at request start:
        bind_request_context(request_id="abc-123", user_id="user-456")
    """
    current = _request_context.get().copy()
    current.update(kwargs)
    _request_context.set(current)


def clear_request_context() -> None:
    """Clear request context at request end."""
    _request_context.set({})


def get_request_context() -> Dict[str, Any]:
    """Get current request context."""
    return _request_context.get().copy()


# =============================================================================
# Sensitive Data Filtering
# =============================================================================

SENSITIVE_KEYS = frozenset({
    "password",
    "secret",
    "token",
    "api_key",
    "auth",
    "credential",
    "access_token",
    "refresh_token",
    "jwt",
    "bearer",
    "prompt",
    "raw_prompt",
    "openai_api_key",
    "anthropic_api_key",
})


def filter_sensitive_data(
    logger: logging.Logger,
    method_name: str,
    event_dict: Dict[str, Any]
) -> Dict[str, Any]:
    """Filter sensitive keys from log output."""
    for key in list(event_dict.keys()):
        if any(sensitive in key.lower() for sensitive in SENSITIVE_KEYS):
            event_dict[key] = "[REDACTED]"
    return event_dict


# =============================================================================
# Context Injection
# =============================================================================

def inject_request_context(
    logger: logging.Logger,
    method_name: str,
    event_dict: Dict[str, Any]
) -> Dict[str, Any]:
    """Inject request context into log entries."""
    context = get_request_context()
    # Don't override existing keys
    for key, value in context.items():
        if key not in event_dict:
            event_dict[key] = value
    return event_dict


def add_service_context(
    logger: logging.Logger,
    method_name: str,
    event_dict: Dict[str, Any]
) -> Dict[str, Any]:
    """Add service-level context."""
    event_dict["service"] = "market_analyst"
    event_dict["environment"] = loaded_config.env
    return event_dict


# =============================================================================
# structlog Configuration
# =============================================================================

def configure_logging() -> None:
    """
    Configure structlog for the application.

    MUST be called during application startup, not at import time.
    """
    # Determine output format based on environment
    if loaded_config.is_local:
        # Console output for local development
        renderer: Processor = structlog.dev.ConsoleRenderer(
            colors=True,
            exception_formatter=structlog.dev.plain_traceback,
        )
    else:
        # JSON output for production (GCP/K8s compatible)
        renderer = structlog.processors.JSONRenderer()

    # Build processor chain
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        add_service_context,
        inject_request_context,
        filter_sensitive_data,
        structlog.processors.UnicodeDecoder(),
    ]

    structlog.configure(
        processors=shared_processors + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Configure stdlib logging
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, loaded_config.log_level.upper()))


def configure_external_library_logging() -> None:
    """
    Configure log levels for external libraries.

    Suppresses noisy logs from HTTP clients, database drivers, etc.
    """
    noisy_loggers = [
        "httpx",
        "httpcore",
        "urllib3",
        "asyncpg",
        "sqlalchemy",
        "sqlalchemy.engine",
        "openai",
        "anthropic",
        "yfinance",
        "praw",
        "temporalio",
        "aiohttp",
    ]

    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)


# =============================================================================
# Logger Factory
# =============================================================================

def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """
    Get a structlog logger for the given module name.

    Usage:
        from config.logging import get_logger
        logger = get_logger(__name__)
        logger.info("event_name", key="value")

    Args:
        name: Module name (typically __name__)

    Returns:
        Bound structlog logger
    """
    return structlog.get_logger(name)


# =============================================================================
# Access Log Context Manager
# =============================================================================

class AccessLogContext:
    """
    Context manager for standardized request logging.

    Usage:
        with AccessLogContext(method="GET", path="/api/v1/items", request_id="abc") as ctx:
            response = handle_request()
            ctx.set_response(response.status_code)
    """

    def __init__(
        self,
        method: str,
        path: str,
        request_id: Optional[str] = None,
    ):
        self.method = method
        self.path = path
        self.request_id = request_id
        self.start_time: float = 0
        self.status_code: Optional[int] = None
        self._logger = get_logger("access")

    def __enter__(self) -> "AccessLogContext":
        self.start_time = time.time()
        if self.request_id:
            bind_request_context(request_id=self.request_id)
        return self

    def set_response(self, status_code: int) -> None:
        """Set response status code."""
        self.status_code = status_code

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        latency_ms = (time.time() - self.start_time) * 1000

        log_kwargs = {
            "method": self.method,
            "path": self.path,
            "latency_ms": round(latency_ms, 2),
        }

        if self.status_code:
            log_kwargs["status_code"] = self.status_code

        if exc_type:
            log_kwargs["error"] = str(exc_val)
            log_kwargs["error_type"] = exc_type.__name__
            self._logger.error("request_failed", **log_kwargs)
        else:
            self._logger.info("request_completed", **log_kwargs)

        clear_request_context()
        return False  # Don't suppress exceptions


class StreamingAPICallLogger:
    """Context manager for streaming response logging."""

    def __init__(self, endpoint: str, method: str):
        self.endpoint = endpoint
        self.method = method
        self.start_time: float = 0
        self._logger = get_logger("streaming")

    def __enter__(self) -> "StreamingAPICallLogger":
        self.start_time = time.time()
        self._logger.info(
            "streaming_started",
            endpoint=self.endpoint,
            method=self.method
        )
        return self

    def log_stream_completion(self, chunk_count: int) -> None:
        """Log stream completion with chunk count."""
        latency_ms = (time.time() - self.start_time) * 1000
        self._logger.info(
            "streaming_completed",
            endpoint=self.endpoint,
            method=self.method,
            chunk_count=chunk_count,
            latency_ms=round(latency_ms, 2)
        )

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        if exc_type:
            latency_ms = (time.time() - self.start_time) * 1000
            self._logger.error(
                "streaming_failed",
                endpoint=self.endpoint,
                method=self.method,
                error=str(exc_val),
                error_type=exc_type.__name__,
                latency_ms=round(latency_ms, 2)
            )
        return False


# Module-level logger for this module
logger = get_logger(__name__)
