"""Example Temporal worker that registers and runs the example workflow."""

from __future__ import annotations

import logging

from temporalio.worker import Worker

from utils.temporal.constants import TASK_QUEUE_DEFAULT
from utils.temporal.temporal_client import TemporalClient
from utils.temporal.worker_registry import register_worker
from utils.temporal.example_workflow import ExampleFileWorkflow, write_text_file_activity

logger = logging.getLogger(__name__)


@register_worker("example")
async def run_example_worker() -> None:
    client = await TemporalClient().get_client()

    worker = Worker(
        client,
        task_queue=TASK_QUEUE_DEFAULT,
        workflows=[ExampleFileWorkflow],
        activities=[write_text_file_activity],
    )

    logger.info("Starting example Temporal worker on task_queue=%s", TASK_QUEUE_DEFAULT)
    await worker.run()
