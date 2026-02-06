# =============================================================================
# utils/temporal/client.py
# =============================================================================
"""
Generalized Temporal client for managing workflows.

Provides a comprehensive interface for interacting with Temporal workflows,
including starting, querying, signaling, and managing workflow lifecycles.

Usage:
    from utils.temporal.client import TemporalClient

    client = TemporalClient()
    workflow_id = await client.start_workflow(
        workflow_class=MyWorkflow,
        workflow_method=MyWorkflow.run,
        args=[input_data],
        task_queue="my_task_queue",
    )
"""
import asyncio
import uuid
from datetime import timedelta
from typing import Any, Callable, Dict, List, Optional, Type

from temporalio.client import Client, WorkflowHandle
from temporalio.common import RetryPolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

from config.logging import get_logger
from config.settings import loaded_config


logger = get_logger(__name__)


class TemporalClient:
    """
    A generalized Temporal client for managing workflows.

    Provides a comprehensive interface for interacting with Temporal workflows,
    including starting, querying, signaling, and managing workflow lifecycles.
    """

    def __init__(
        self,
        host: Optional[str] = None,
        namespace: str = "default",
    ):
        """
        Initialize the Temporal client.

        Args:
            host: Temporal server host (defaults to config)
            namespace: Temporal namespace (defaults to "default")
        """
        self._client: Optional[Client] = None
        self._host = host or loaded_config.temporal_host
        self._namespace = namespace

    async def get_client(self) -> Client:
        """Get or create Temporal client connection."""
        if not self._client:
            self._client = await Client.connect(
                target_host=self._host,
                namespace=self._namespace
            )
            logger.info(
                "temporal_client_connected",
                host=self._host,
                namespace=self._namespace
            )
        return self._client

    # =========================================================================
    # Workflow Execution
    # =========================================================================

    async def start_workflow(
        self,
        workflow_class: Type,
        workflow_method: Callable,
        args: Optional[List[Any]] = None,
        workflow_id: Optional[str] = None,
        task_queue: str = "default",
        execution_timeout: Optional[timedelta] = None,
        run_timeout: Optional[timedelta] = None,
        task_timeout: Optional[timedelta] = None,
        retry_policy: Optional[RetryPolicy] = None,
        memo: Optional[Dict[str, Any]] = None,
        search_attributes: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Start a new workflow execution.

        Args:
            workflow_class: The workflow class to execute
            workflow_method: The workflow method (usually workflow_class.run)
            args: Arguments to pass to the workflow
            workflow_id: Unique identifier (auto-generated if None)
            task_queue: Task queue name
            execution_timeout: Max time for entire workflow
            run_timeout: Max time for single run
            task_timeout: Max time for tasks
            retry_policy: Retry policy
            memo: Memo data
            search_attributes: Search attributes

        Returns:
            str: The workflow execution ID

        Raises:
            WorkflowAlreadyStartedError: If workflow with ID already exists
        """
        client = await self.get_client()
        args = args or []

        if not workflow_id:
            workflow_id = f"{workflow_class.__name__.lower()}-{uuid.uuid4()}"

        try:
            handle = await client.start_workflow(
                workflow_method,
                *args,
                id=workflow_id,
                task_queue=task_queue,
                execution_timeout=execution_timeout,
                run_timeout=run_timeout,
                task_timeout=task_timeout,
                retry_policy=retry_policy,
                memo=memo,
                search_attributes=search_attributes,
            )

            logger.info(
                "workflow_started",
                workflow_id=handle.id,
                workflow_type=workflow_class.__name__,
                task_queue=task_queue,
            )

            return handle.id

        except WorkflowAlreadyStartedError:
            logger.warning(
                "workflow_already_started",
                workflow_id=workflow_id,
            )
            raise

    async def get_workflow_handle(
        self,
        workflow_id: str,
        run_id: Optional[str] = None
    ) -> WorkflowHandle:
        """Get a handle to an existing workflow."""
        client = await self.get_client()
        return client.get_workflow_handle(workflow_id, run_id=run_id)

    # =========================================================================
    # Workflow Status & Queries
    # =========================================================================

    async def get_workflow_status(
        self,
        workflow_id: str,
        run_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get the status of a workflow."""
        handle = await self.get_workflow_handle(workflow_id, run_id)
        description = await handle.describe()

        return {
            "workflow_id": workflow_id,
            "run_id": description.run_id,
            "status": description.status.name,
            "start_time": description.start_time.isoformat() if description.start_time else None,
            "execution_time": description.execution_time.total_seconds() if description.execution_time else None,
            "close_time": description.close_time.isoformat() if description.close_time else None,
            "task_queue": description.task_queue,
            "workflow_type": description.workflow_type,
        }

    async def query_workflow(
        self,
        workflow_id: str,
        query_name: str,
        args: Optional[List[Any]] = None,
        run_id: Optional[str] = None,
    ) -> Any:
        """Query a workflow for information."""
        args = args or []
        handle = await self.get_workflow_handle(workflow_id, run_id)
        return await handle.query(query_name, *args)

    # =========================================================================
    # Workflow Signals & Control
    # =========================================================================

    async def signal_workflow(
        self,
        workflow_id: str,
        signal_name: str,
        args: Optional[List[Any]] = None,
        run_id: Optional[str] = None,
    ) -> None:
        """Send a signal to a running workflow."""
        args = args or []
        handle = await self.get_workflow_handle(workflow_id, run_id)
        await handle.signal(signal_name, *args)

        logger.info(
            "workflow_signaled",
            workflow_id=workflow_id,
            signal_name=signal_name,
        )

    async def cancel_workflow(
        self,
        workflow_id: str,
        run_id: Optional[str] = None
    ) -> None:
        """Cancel a running workflow."""
        handle = await self.get_workflow_handle(workflow_id, run_id)
        await handle.cancel()

        logger.info("workflow_cancelled", workflow_id=workflow_id)

    async def terminate_workflow(
        self,
        workflow_id: str,
        reason: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> None:
        """Terminate a workflow immediately."""
        handle = await self.get_workflow_handle(workflow_id, run_id)
        await handle.terminate(reason=reason)

        logger.warning(
            "workflow_terminated",
            workflow_id=workflow_id,
            reason=reason,
        )

    # =========================================================================
    # Workflow Results
    # =========================================================================

    async def wait_for_workflow_result(
        self,
        workflow_id: str,
        timeout: Optional[timedelta] = None,
        run_id: Optional[str] = None,
    ) -> Any:
        """Wait for a workflow to complete and return its result."""
        handle = await self.get_workflow_handle(workflow_id, run_id)

        if timeout:
            result = await asyncio.wait_for(
                handle.result(),
                timeout=timeout.total_seconds()
            )
        else:
            result = await handle.result()

        return result

    async def list_workflows(
        self,
        query: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """List workflows based on query criteria."""
        client = await self.get_client()
        workflows = []

        async for workflow in client.list_workflows(query or "", page_size=limit):
            workflows.append({
                "workflow_id": workflow.id,
                "run_id": workflow.run_id,
                "workflow_type": workflow.workflow_type,
                "status": workflow.status.name,
                "start_time": workflow.start_time.isoformat() if workflow.start_time else None,
                "execution_time": workflow.execution_time.total_seconds() if workflow.execution_time else None,
                "close_time": workflow.close_time.isoformat() if workflow.close_time else None,
                "task_queue": workflow.task_queue,
            })

            if len(workflows) >= limit:
                break

        return workflows

    async def close(self) -> None:
        """Close the Temporal client connection."""
        if self._client:
            # Temporal client doesn't have explicit close, but we can reset
            self._client = None
            logger.info("temporal_client_closed")
