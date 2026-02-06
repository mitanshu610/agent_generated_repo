# =============================================================================
# utils/agent_tracking/token_tracker.py
# =============================================================================
"""
Token tracking context manager for agent runs.

CRITICAL: This uses short-lived database sessions per operation.
Sessions are NOT held across the agent execution.

Usage:
    async with track_agent_run(
        agent_name="analyst_team.fundamentals",
        request_id="abc-123",
        model="gpt-4o",
    ) as tracker:
        result = await agent.ainvoke(...)
        tracker.record_result(result)
"""
import time
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict, Optional
from uuid import UUID

from prometheus_client import Counter

from config.logging import get_logger
from utils.connection_handler import get_connection_handler_for_app
from utils.agent_tracking.dao import AgentRunDAO


logger = get_logger(__name__)


# =============================================================================
# Prometheus Metrics
# =============================================================================

llm_tokens_counter = Counter(
    "llm_tokens_total",
    "Total LLM tokens used",
    ["model", "type", "agent_name"]
)

agent_runs_counter = Counter(
    "agent_runs_total",
    "Total agent runs",
    ["agent_name", "status"]
)


# =============================================================================
# Token Extraction
# =============================================================================

def extract_token_usage(result: Any) -> Dict[str, int]:
    """
    Extract token usage from LangChain/LangGraph result.

    Handles various result formats from different providers.

    Args:
        result: Agent execution result

    Returns:
        Dict with prompt_tokens, completion_tokens, total_tokens
    """
    tokens = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
    }

    if result is None:
        return tokens

    # Try to extract from LangChain message metadata
    if hasattr(result, "get") and callable(result.get):
        # LangGraph state dict
        messages = result.get("messages", [])
        for msg in messages:
            if hasattr(msg, "response_metadata"):
                metadata = msg.response_metadata
                if "token_usage" in metadata:
                    usage = metadata["token_usage"]
                    tokens["prompt_tokens"] += usage.get("prompt_tokens", 0)
                    tokens["completion_tokens"] += usage.get("completion_tokens", 0)
                    tokens["total_tokens"] += usage.get("total_tokens", 0)
                elif "usage" in metadata:
                    usage = metadata["usage"]
                    tokens["prompt_tokens"] += usage.get("input_tokens", 0)
                    tokens["completion_tokens"] += usage.get("output_tokens", 0)
                    tokens["total_tokens"] += (
                        usage.get("input_tokens", 0) + usage.get("output_tokens", 0)
                    )

    # Try direct attribute access
    if hasattr(result, "response_metadata"):
        metadata = result.response_metadata
        if "token_usage" in metadata:
            usage = metadata["token_usage"]
            tokens["prompt_tokens"] = usage.get("prompt_tokens", 0)
            tokens["completion_tokens"] = usage.get("completion_tokens", 0)
            tokens["total_tokens"] = usage.get("total_tokens", 0)

    # Ensure total is calculated if not provided
    if tokens["total_tokens"] == 0:
        tokens["total_tokens"] = tokens["prompt_tokens"] + tokens["completion_tokens"]

    return tokens


# =============================================================================
# Agent Run Tracker
# =============================================================================

class AgentRunTracker:
    """
    Tracker for a single agent run.

    Manages token counting, timing, and database persistence.
    Sessions are created only when needed (not held during execution).
    """

    def __init__(
        self,
        agent_name: str,
        request_id: Optional[str] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        graph_name: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize tracker.

        Args:
            agent_name: Full agent name (e.g., "analyst_team.fundamentals")
            request_id: Request ID for distributed tracing
            model: LLM model used
            provider: LLM provider
            graph_name: LangGraph graph name
            metadata: Additional data to store
        """
        self.agent_name = agent_name
        self.request_id = request_id
        self.model = model
        self.provider = provider
        self.graph_name = graph_name
        self.metadata = metadata or {}

        # Track timing
        self.start_time: float = 0
        self.end_time: float = 0

        # Store run ID (not ORM object)
        self.run_id: Optional[UUID] = None

        # Token counts
        self.prompt_tokens: int = 0
        self.completion_tokens: int = 0
        self.total_tokens: int = 0

        # Error tracking
        self.error: Optional[str] = None

    async def _create_run(self) -> Optional[UUID]:
        """
        Create agent run record using short-lived session.

        Returns:
            Run ID or None if creation failed
        """
        try:
            async with get_connection_handler_for_app() as connection_handler:
                dao = AgentRunDAO(connection_handler.session)
                run = await dao.create_run(
                    agent_name=self.agent_name,
                    request_id=self.request_id,
                    graph_name=self.graph_name,
                    model=self.model,
                    provider=self.provider,
                    metadata=self.metadata,
                )
                await connection_handler.session_commit()
                return run.id
        except Exception as e:
            logger.warning(
                "agent_run_create_failed",
                agent_name=self.agent_name,
                error=str(e),
            )
            return None

    async def _update_run_success(self) -> None:
        """Update run as succeeded using short-lived session."""
        if not self.run_id:
            return

        latency_ms = (self.end_time - self.start_time) * 1000

        try:
            async with get_connection_handler_for_app() as connection_handler:
                dao = AgentRunDAO(connection_handler.session)
                await dao.update_run_success(
                    run_id=self.run_id,
                    prompt_tokens=self.prompt_tokens,
                    completion_tokens=self.completion_tokens,
                    total_tokens=self.total_tokens,
                    latency_ms=latency_ms,
                )
                await connection_handler.session_commit()

            # Update Prometheus metrics
            llm_tokens_counter.labels(
                model=self.model or "unknown",
                type="prompt",
                agent_name=self.agent_name,
            ).inc(self.prompt_tokens)

            llm_tokens_counter.labels(
                model=self.model or "unknown",
                type="completion",
                agent_name=self.agent_name,
            ).inc(self.completion_tokens)

            agent_runs_counter.labels(
                agent_name=self.agent_name,
                status="succeeded",
            ).inc()

            logger.info(
                "agent_run_completed",
                agent_name=self.agent_name,
                run_id=str(self.run_id),
                prompt_tokens=self.prompt_tokens,
                completion_tokens=self.completion_tokens,
                total_tokens=self.total_tokens,
                latency_ms=round(latency_ms, 2),
            )

        except Exception as e:
            logger.warning(
                "agent_run_update_failed",
                agent_name=self.agent_name,
                run_id=str(self.run_id),
                error=str(e),
            )

    async def _update_run_failed(self) -> None:
        """Update run as failed using short-lived session."""
        if not self.run_id:
            return

        latency_ms = (self.end_time - self.start_time) * 1000

        try:
            async with get_connection_handler_for_app() as connection_handler:
                dao = AgentRunDAO(connection_handler.session)
                await dao.update_run_failed(
                    run_id=self.run_id,
                    error_message=self.error or "Unknown error",
                    latency_ms=latency_ms,
                    prompt_tokens=self.prompt_tokens,
                    completion_tokens=self.completion_tokens,
                    total_tokens=self.total_tokens,
                )
                await connection_handler.session_commit()

            # Update Prometheus metrics
            agent_runs_counter.labels(
                agent_name=self.agent_name,
                status="failed",
            ).inc()

            logger.error(
                "agent_run_failed",
                agent_name=self.agent_name,
                run_id=str(self.run_id),
                error=self.error,
                latency_ms=round(latency_ms, 2),
            )

        except Exception as e:
            logger.warning(
                "agent_run_update_failed",
                agent_name=self.agent_name,
                run_id=str(self.run_id),
                error=str(e),
            )

    def record_result(self, result: Any) -> None:
        """
        Record token usage from agent result.

        Args:
            result: Agent execution result
        """
        tokens = extract_token_usage(result)
        self.prompt_tokens += tokens["prompt_tokens"]
        self.completion_tokens += tokens["completion_tokens"]
        self.total_tokens += tokens["total_tokens"]

    def add_tokens(
        self,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
    ) -> None:
        """
        Manually add token counts.

        Args:
            prompt_tokens: Input tokens to add
            completion_tokens: Output tokens to add
        """
        self.prompt_tokens += prompt_tokens
        self.completion_tokens += completion_tokens
        self.total_tokens += prompt_tokens + completion_tokens

    async def __aenter__(self) -> "AgentRunTracker":
        """Start tracking on context entry."""
        self.start_time = time.time()
        self.run_id = await self._create_run()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> bool:
        """Finalize tracking on context exit."""
        self.end_time = time.time()

        if exc_type:
            self.error = str(exc_val)
            await self._update_run_failed()
        else:
            await self._update_run_success()

        return False  # Don't suppress exceptions


# =============================================================================
# Convenience Context Manager
# =============================================================================

@asynccontextmanager
async def track_agent_run(
    agent_name: str,
    request_id: Optional[str] = None,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    graph_name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> AsyncGenerator[AgentRunTracker, None]:
    """
    Context manager for tracking agent runs.

    Usage:
        async with track_agent_run(
            agent_name="analyst_team.fundamentals",
            request_id="abc-123",
            model="gpt-4o",
        ) as tracker:
            result = await agent.ainvoke(...)
            tracker.record_result(result)

    Args:
        agent_name: Full agent name
        request_id: Request ID for tracing
        model: LLM model used
        provider: LLM provider
        graph_name: LangGraph graph name
        metadata: Additional data

    Yields:
        AgentRunTracker instance
    """
    tracker = AgentRunTracker(
        agent_name=agent_name,
        request_id=request_id,
        model=model,
        provider=provider,
        graph_name=graph_name,
        metadata=metadata,
    )

    async with tracker:
        yield tracker
