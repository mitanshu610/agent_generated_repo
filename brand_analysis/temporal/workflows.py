"""Temporal workflows for brand_analysis."""

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from brand_analysis.temporal.activities import (
        brand_analysis_mark_running_activity,
        brand_analysis_run_activity,
        brand_analysis_mark_failed_activity,
    )


@workflow.defn
class BrandAnalysisWorkflow:
    @workflow.run
    async def run(self, job_id: str) -> dict:
        workflow.logger.info(f"Starting BrandAnalysisWorkflow for job_id={job_id}")

        try:
            await workflow.execute_activity(
                brand_analysis_mark_running_activity,
                args=[job_id],
                start_to_close_timeout=timedelta(seconds=20),
                retry_policy=RetryPolicy(maximum_attempts=3, initial_interval=timedelta(seconds=1)),
            )

            result = await workflow.execute_activity(
                brand_analysis_run_activity,
                args=[job_id],
                start_to_close_timeout=timedelta(minutes=15),
                retry_policy=RetryPolicy(maximum_attempts=2, initial_interval=timedelta(seconds=2)),
            )
            return result
        except Exception as e:
            workflow.logger.error(f"BrandAnalysisWorkflow failed: {e}")
            await workflow.execute_activity(
                brand_analysis_mark_failed_activity,
                args=[job_id, str(e)],
                start_to_close_timeout=timedelta(seconds=20),
                retry_policy=RetryPolicy(maximum_attempts=1),
            )
            return {"job_id": job_id, "status": "failed", "error": str(e)}
