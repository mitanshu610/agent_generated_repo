# =============================================================================
# utils/load_config.py
# =============================================================================
"""
Application startup and shutdown handlers.

Initializes logging, database connections, and observability.
"""
from typing import Optional

import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

from config.settings import loaded_config
from config.logging import configure_logging, configure_external_library_logging, get_logger


logger = get_logger(__name__)


async def init_connections() -> None:
    """
    Initialize database and other service connections.

    Called during application startup.
    """
    # Initialize database engine
    from utils.connection_handler import get_engine

    engine = get_engine()
    logger.info("database_engine_initialized")


async def close_connections() -> None:
    """
    Close database and other service connections.

    Called during application shutdown.
    """
    from utils.connection_handler import close_engine

    await close_engine()
    logger.info("connections_closed")


def init_sentry() -> None:
    """
    Initialize Sentry error tracking and performance monitoring.

    Only enabled in staging and production environments.
    """
    if not loaded_config.sentry_dsn:
        logger.info("sentry_disabled", reason="no_dsn")
        return

    if loaded_config.is_local:
        logger.info("sentry_disabled", reason="local_environment")
        return

    sentry_sdk.init(
        dsn=loaded_config.sentry_dsn,
        environment=loaded_config.env,
        traces_sample_rate=loaded_config.sentry_traces_sample_rate,
        integrations=[
            FastApiIntegration(transaction_style="endpoint"),
            SqlalchemyIntegration(),
        ],
        send_default_pii=False,
    )

    logger.info(
        "sentry_initialized",
        environment=loaded_config.env,
        traces_sample_rate=loaded_config.sentry_traces_sample_rate,
    )


async def run_on_startup() -> None:
    """
    Run all startup initialization tasks.

    Called by FastAPI lifespan on application start.
    """
    # Configure logging first
    configure_logging()
    configure_external_library_logging()

    logger.info(
        "application_starting",
        env=loaded_config.env,
        debug=loaded_config.debug,
    )

    # Initialize Sentry
    init_sentry()

    # Initialize database connections
    await init_connections()

    logger.info("application_started")


async def run_on_exit() -> None:
    """
    Run all shutdown cleanup tasks.

    Called by FastAPI lifespan on application shutdown.
    """
    logger.info("application_stopping")

    # Close database connections
    await close_connections()

    logger.info("application_stopped")
