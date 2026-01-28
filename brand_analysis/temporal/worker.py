"""Temporal worker configuration for brand_analysis."""

from temporalio.worker import Worker

from utils.temporal.temporal_client import get_temporal_client

from brand_analysis.temporal.workflows import BrandAnalysisWorkflow
from brand_analysis.temporal.activities import (
    brand_analysis_mark_running_activity,
    brand_analysis_run_activity,
    brand_analysis_mark_failed_activity,
)


TASK_QUEUE = "brand_analysis_task_queue"


async def run_brand_analysis_worker() -> None:
    client = await get_temporal_client()
    worker = Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[BrandAnalysisWorkflow],
        activities=[
            brand_analysis_mark_running_activity,
            brand_analysis_run_activity,
            brand_analysis_mark_failed_activity,
        ],
    )
    await worker.run()
