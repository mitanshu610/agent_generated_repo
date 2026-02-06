# =============================================================================
# utils/agent_tracking/models.py
# =============================================================================
"""
SQLAlchemy models for agent run tracking.

Tracks token usage, latency, and status for all agent executions.
"""
from typing import Literal

import uuid6
from sqlalchemy import Column, String, Integer, Float, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB

from utils.sqlalchemy import Base, EpochTimestampMixin


# =============================================================================
# Type Literals
# =============================================================================

AgentRunStatus = Literal["started", "succeeded", "failed"]


# =============================================================================
# AgentRun Model
# =============================================================================

class AgentRun(Base, EpochTimestampMixin):
    """
    Model for tracking agent execution runs.

    Stores token usage, latency, and metadata for observability
    and cost tracking.

    Attributes:
        id: UUIDv7 primary key
        request_id: Request ID for distributed tracing
        agent_name: Full agent name (e.g., "analyst_team.fundamentals")
        graph_name: LangGraph graph name if applicable
        status: Run status (started, succeeded, failed)
        model: LLM model used
        provider: LLM provider (openai, anthropic)
        prompt_tokens: Input token count
        completion_tokens: Output token count
        total_tokens: Total token count
        latency_ms: Execution time in milliseconds
        error_message: Error message if failed
        metadata: Additional structured data (JSONB)
    """

    __tablename__ = "agent_runs"

    # Primary key
    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        nullable=False,
        default=uuid6.uuid7
    )

    # Tracing fields
    request_id = Column(String, nullable=True, index=True)
    agent_name = Column(String, nullable=False, index=True)
    graph_name = Column(String, nullable=True, index=True)

    # Status
    status = Column(String, nullable=False, default="started")

    # Model info
    model = Column(String, nullable=True)
    provider = Column(String, nullable=True)

    # Token usage
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    total_tokens = Column(Integer, nullable=False, default=0)

    # Performance
    latency_ms = Column(Float, nullable=True)

    # Error tracking
    error_message = Column(String, nullable=True)

    # Flexible metadata
    metadata = Column(JSONB, nullable=True)

    # Indexes for common queries
    __table_args__ = (
        Index(
            "ix_agent_runs_agent_status",
            "agent_name",
            "status",
            "created_at",
        ),
        Index(
            "ix_agent_runs_request",
            "request_id",
            "created_at",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<AgentRun(id={self.id}, agent={self.agent_name}, "
            f"status={self.status}, tokens={self.total_tokens})>"
        )
