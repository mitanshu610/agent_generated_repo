"""Temporal worker runner + file-based health/readiness loops.

Creates/updates files that can be used by Kubernetes liveness/readiness probes.
File I/O is wrapped with try/except as requested.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import aiofiles

from utils.temporal.constants import (
    HEALTH_CHECK_CONSUMER_TIME,
    HEALTH_CHECK_FILENAME,
    READY_CHECK_CONSUMER_TIME,
    READY_CHECK_FILENAME,
)
from utils.temporal.worker_registry import get_all_workers

logger = logging.getLogger(__name__)


async def _touch_file(path: str) -> None:
    try:
        async with aiofiles.open(path, "w") as out:
            await out.write(" ")
            await out.flush()
    except Exception:
        logger.exception("Failed writing health file: %s", path)


async def _healthz_loop() -> None:
    while True:
        await _touch_file(HEALTH_CHECK_FILENAME)
        await asyncio.sleep(HEALTH_CHECK_CONSUMER_TIME)


async def _readyz_loop() -> None:
    while True:
        await _touch_file(READY_CHECK_FILENAME)
        await asyncio.sleep(READY_CHECK_CONSUMER_TIME)


async def run_worker(worker_name: str, *, enable_health_files: bool = True) -> None:
    workers = get_all_workers()
    worker = workers.get(worker_name)
    if not worker:
        raise ValueError(f"Worker with name '{worker_name}' not registered")

    asyncio.create_task(worker())

    if enable_health_files:
        asyncio.create_task(_healthz_loop())
        asyncio.create_task(_readyz_loop())

    tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for r in results:
        if isinstance(r, Exception):
            logger.error("Exception in background task: %s", r)
