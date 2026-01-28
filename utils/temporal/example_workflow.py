"""Example Temporal workflow/activity pair.

This is a minimal example you can use as a reference.
"""

from __future__ import annotations

from datetime import timedelta

from temporalio import activity, workflow


@activity.defn
async def write_text_file_activity(path: str, content: str) -> bool:
    """Writes content to a file. File I/O is wrapped with try/except."""

    try:
        # Use plain sync I/O inside an activity (it's OK; activities can block).
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    except Exception as e:
        activity.logger.error("Failed writing file %s: %s", path, e)
        raise


@workflow.defn
class ExampleFileWorkflow:
    @workflow.run
    async def run(self, path: str, content: str) -> bool:
        return await workflow.execute_activity(
            write_text_file_activity,
            args=[path, content],
            start_to_close_timeout=timedelta(seconds=30),
        )
