# =============================================================================
# utils/temporal/health.py
# =============================================================================
"""
Temporal worker health checks for Kubernetes.

Writes to files that K8s liveness/readiness probes check.
"""
import asyncio
import logging

import aiofiles

from utils.temporal.constants import (
    HEALTH_CHECK_CONSUMER_TIME,
    HEALTH_CHECK_FILENAME,
    HEALTH_CHECK_LOG_INFO_MESSAGE,
    READY_CHECK_CONSUMER_TIME,
    READY_CHECK_FILENAME,
    READY_CHECK_LOG_INFO_MESSAGE
)
from utils.temporal.worker_registry import get_all_workers


logger = logging.getLogger(__name__)


async def _healthz():
    """
    Perform health check on consumer every N seconds.

    Writes to a file that K8s liveness probe checks.
    """
    while True:
        async with aiofiles.open(HEALTH_CHECK_FILENAME, 'w') as out:
            await out.write(' ')
            await out.flush()
            logger.debug(HEALTH_CHECK_LOG_INFO_MESSAGE)
        await asyncio.sleep(HEALTH_CHECK_CONSUMER_TIME)


async def _readyz():
    """
    Perform ready check on consumer every N seconds.

    Writes to a file that K8s readiness probe checks.
    """
    while True:
        async with aiofiles.open(READY_CHECK_FILENAME, 'w') as out:
            await out.write(' ')
            await out.flush()
            logger.debug(READY_CHECK_LOG_INFO_MESSAGE)
        await asyncio.sleep(READY_CHECK_CONSUMER_TIME)


async def run_worker(worker_name: str):
    """
    Run the Temporal worker for scheduled tasks.

    Args:
        worker_name: Name of the registered worker to run

    This function:
    1. Initializes database/service connections
    2. Looks up the worker by name from registry
    3. Starts the worker as a background task
    4. Starts health check tasks
    5. Awaits all tasks (runs forever)
    """
    # Import here to avoid circular imports
    from utils.load_config import init_connections

    # Initialize connections (DB, Redis, etc.)
    await init_connections()

    # Get all registered workers
    workers = get_all_workers()

    # Find and start the requested worker
    worker = workers.get(worker_name)
    if worker:
        asyncio.create_task(worker())
        print(f"Started worker: {worker_name}")
    else:
        print(f"Worker with name: {worker_name} not registered!")
        print(f"Available workers: {list(workers.keys())}")
        return

    # Start health check background tasks
    asyncio.create_task(_healthz())
    asyncio.create_task(_readyz())

    # Wait for all tasks (run forever)
    all_tasks = asyncio.all_tasks()
    executed_tasks = asyncio.gather(*all_tasks, return_exceptions=True)
    results = await executed_tasks

    # Log any exceptions
    for result in results:
        if isinstance(result, Exception):
            print(f"Exception in a task: {result}")
