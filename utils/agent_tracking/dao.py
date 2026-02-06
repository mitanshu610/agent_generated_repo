# =============================================================================
# utils/agent_tracking/dao.py
# =============================================================================
"""
DAO for agent run tracking.
"""
from typing import Dict, List, Optional, Any
from uuid import UUID

from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from utils.dao import BaseDAO
from utils.agent_tracking.models import AgentRun


class AgentRunDAO(BaseDAO):
    """DAO for AgentRun model operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, db_model=AgentRun)

    # =========================================================================
    # Create Operations
    # =========================================================================

    async def create_run(
        self,
        agent_name: str,
        request_id: Optional[str] = None,
        graph_name: Optional[str] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentRun:
        """
        Create a new agent run record.

        Args:
            agent_name: Full agent name
            request_id: Request ID for tracing
            graph_name: LangGraph graph name
            model: LLM model used
            provider: LLM provider
            metadata: Additional data

        Returns:
            Created AgentRun
        """
        return self.add_object(
            agent_name=agent_name,
            request_id=request_id,
            graph_name=graph_name,
            model=model,
            provider=provider,
            status="started",
            metadata=metadata or {},
        )

    # =========================================================================
    # Update Operations
    # =========================================================================

    async def update_run_success(
        self,
        run_id: UUID,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        latency_ms: float,
        metadata_update: Optional[Dict[str, Any]] = None,
    ) -> Optional[AgentRun]:
        """
        Update a run as succeeded with token counts.

        Args:
            run_id: Run ID
            prompt_tokens: Input tokens
            completion_tokens: Output tokens
            total_tokens: Total tokens
            latency_ms: Execution time
            metadata_update: Additional metadata to merge

        Returns:
            Updated AgentRun or None
        """
        query = select(AgentRun).where(AgentRun.id == run_id)
        result = await self._execute_query(query)
        run = result.scalar_one_or_none()

        if not run:
            return None

        run.status = "succeeded"
        run.prompt_tokens = prompt_tokens
        run.completion_tokens = completion_tokens
        run.total_tokens = total_tokens
        run.latency_ms = latency_ms

        if metadata_update and run.metadata:
            run.metadata.update(metadata_update)
            self.flag_modified(run, "metadata")

        await self._flush()
        return run

    async def update_run_failed(
        self,
        run_id: UUID,
        error_message: str,
        latency_ms: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
    ) -> Optional[AgentRun]:
        """
        Update a run as failed.

        Args:
            run_id: Run ID
            error_message: Error description
            latency_ms: Execution time
            prompt_tokens: Input tokens (if any)
            completion_tokens: Output tokens (if any)
            total_tokens: Total tokens (if any)

        Returns:
            Updated AgentRun or None
        """
        query = select(AgentRun).where(AgentRun.id == run_id)
        result = await self._execute_query(query)
        run = result.scalar_one_or_none()

        if not run:
            return None

        run.status = "failed"
        run.error_message = error_message[:1000]  # Limit error message length
        run.latency_ms = latency_ms
        run.prompt_tokens = prompt_tokens
        run.completion_tokens = completion_tokens
        run.total_tokens = total_tokens

        await self._flush()
        return run

    # =========================================================================
    # Query Operations
    # =========================================================================

    async def get_by_request_id(self, request_id: str) -> List[AgentRun]:
        """Get all runs for a request ID."""
        query = (
            select(AgentRun)
            .where(AgentRun.request_id == request_id)
            .order_by(desc(AgentRun.created_at))
        )
        result = await self._execute_query(query)
        return list(result.scalars().all())

    async def get_recent_runs(
        self,
        agent_name: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> List[AgentRun]:
        """Get recent runs with optional filters."""
        query = select(AgentRun)

        if agent_name:
            query = query.where(AgentRun.agent_name == agent_name)
        if status:
            query = query.where(AgentRun.status == status)

        query = query.order_by(desc(AgentRun.created_at)).limit(limit)
        result = await self._execute_query(query)
        return list(result.scalars().all())

    # =========================================================================
    # Aggregation Operations
    # =========================================================================

    async def get_token_totals(
        self,
        agent_name: Optional[str] = None,
        since_epoch: Optional[int] = None,
    ) -> Dict[str, int]:
        """
        Get total token usage.

        Args:
            agent_name: Filter by agent name
            since_epoch: Only count runs after this timestamp

        Returns:
            Dict with prompt_tokens, completion_tokens, total_tokens
        """
        query = select(
            func.sum(AgentRun.prompt_tokens).label("prompt_tokens"),
            func.sum(AgentRun.completion_tokens).label("completion_tokens"),
            func.sum(AgentRun.total_tokens).label("total_tokens"),
        ).where(AgentRun.status == "succeeded")

        if agent_name:
            query = query.where(AgentRun.agent_name == agent_name)
        if since_epoch:
            query = query.where(AgentRun.created_at >= since_epoch)

        result = await self._execute_query(query)
        row = result.first()

        return {
            "prompt_tokens": row.prompt_tokens or 0,
            "completion_tokens": row.completion_tokens or 0,
            "total_tokens": row.total_tokens or 0,
        }

    async def get_run_stats(
        self,
        agent_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get run statistics for an agent."""
        query = select(
            func.count().label("total_runs"),
            func.sum(func.cast(AgentRun.status == "succeeded", Integer)).label("successful_runs"),
            func.sum(func.cast(AgentRun.status == "failed", Integer)).label("failed_runs"),
            func.avg(AgentRun.latency_ms).label("avg_latency_ms"),
            func.avg(AgentRun.total_tokens).label("avg_tokens"),
        )

        if agent_name:
            query = query.where(AgentRun.agent_name == agent_name)

        result = await self._execute_query(query)
        row = result.first()

        return {
            "total_runs": row.total_runs or 0,
            "successful_runs": row.successful_runs or 0,
            "failed_runs": row.failed_runs or 0,
            "avg_latency_ms": round(row.avg_latency_ms or 0, 2),
            "avg_tokens": round(row.avg_tokens or 0, 2),
        }
