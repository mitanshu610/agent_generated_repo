from __future__ import annotations

import logging
import uuid
from datetime import timedelta
from typing import Any, Callable, Dict, List, Optional

from temporalio.client import Client, WorkflowHandle
from temporalio.common import RetryPolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

from config.settings import loaded_config
from utils.temporal.constants import TEMPORAL_NAMESPACE_DEFAULT, TASK_QUEUE_DEFAULT


class TemporalClient:
    """Reusable Temporal client wrapper.

    Notes:
        - Uses a lazy connection: connect on first use.
        - Keeps one client instance per wrapper instance.
    """

    def __init__(
        self,
        host: Optional[str] = None,
        namespace: str = TEMPORAL_NAMESPACE_DEFAULT,
        logger_instance: Optional[logging.Logger] = None,
    ) -> None:
        self._client: Optional[Client] = None
        self._host = host or getattr(loaded_config, "temporal_host", None) or "localhost:7233"
        self._namespace = namespace
        self._logger = logger_instance or logging.getLogger(__name__)

    async def get_client(self) -> Client:
        if self._client is None:
            self._client = await Client.connect(
                target_host=self._host,
                namespace=self._namespace,
            )
            self._logger.info(
                "Connected to Temporal at %s (namespace=%s)",
                self._host,
                self._namespace,
            )
        return self._client

    async def start_workflow(
        self,
        workflow_class: Any,
        workflow_method: Callable,
        args: Optional[List[Any]] = None,
        workflow_id: Optional[str] = None,
        task_queue: str = TASK_QUEUE_DEFAULT,
        execution_timeout: Optional[timedelta] = None,
        run_timeout: Optional[timedelta] = None,
        task_timeout: Optional[timedelta] = None,
        retry_policy: Optional[RetryPolicy] = None,
        memo: Optional[Dict[str, Any]] = None,
        search_attributes: Optional[Dict[str, Any]] = None,
    ) -> str:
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
            return handle.id
        except WorkflowAlreadyStartedError:
            raise

    async def get_workflow_handle(
        self, workflow_id: str, run_id: Optional[str] = None
    ) -> WorkflowHandle:
        client = await self.get_client()
        return client.get_workflow_handle(workflow_id, run_id=run_id)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
