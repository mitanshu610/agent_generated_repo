# =============================================================================
# orchestration/models.py
# =============================================================================
"""
Database models for trading orchestration.
"""
from typing import Literal

import uuid6
from sqlalchemy import Column, String, Float, Integer, Boolean, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB

from utils.sqlalchemy import Base, EpochTimestampMixin


# =============================================================================
# Type Literals
# =============================================================================

SessionStatus = Literal["pending", "analyzing", "researching", "risk_assessment", "proposing", "authorizing", "executing", "completed", "failed"]
DecisionOutcome = Literal["buy", "sell", "hold", "rejected"]


# =============================================================================
# Trading Session Model
# =============================================================================

class TradingSession(Base, EpochTimestampMixin):
    """
    Represents a complete trading analysis session.

    Tracks the progress through all stages of the trading workflow.
    """

    __tablename__ = "trading_sessions"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        nullable=False,
        default=uuid6.uuid7
    )

    # Request info
    symbol = Column(String, nullable=False, index=True)
    request_id = Column(String, nullable=True, index=True)

    # Status
    status = Column(String, nullable=False, default="pending")

    # Configuration
    risk_profile = Column(String, nullable=False, default="neutral")
    model_provider = Column(String, nullable=True)
    model_name = Column(String, nullable=True)

    # Results (populated as stages complete)
    analyst_outputs = Column(JSONB, nullable=True)
    researcher_output = Column(JSONB, nullable=True)
    risk_assessment = Column(JSONB, nullable=True)
    trading_proposal = Column(JSONB, nullable=True)
    authorization = Column(JSONB, nullable=True)
    execution_result = Column(JSONB, nullable=True)

    # Final decision
    final_signal = Column(String, nullable=True)
    final_confidence = Column(Float, nullable=True)

    # Performance tracking
    latency_ms = Column(Float, nullable=True)
    error_message = Column(String, nullable=True)

    __table_args__ = (
        Index("ix_trading_sessions_symbol_status", "symbol", "status", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<TradingSession(id={self.id}, symbol={self.symbol}, status={self.status})>"


# =============================================================================
# Trading Decision Model
# =============================================================================

class TradingDecision(Base, EpochTimestampMixin):
    """
    Represents a final trading decision from a session.

    Stores the actionable outcome for tracking and analysis.
    """

    __tablename__ = "trading_decisions"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        nullable=False,
        default=uuid6.uuid7
    )

    # Session reference
    session_id = Column(
        UUID(as_uuid=True),
        nullable=False,
        index=True
    )

    # Decision details
    symbol = Column(String, nullable=False, index=True)
    action = Column(String, nullable=False)  # BUY, SELL, HOLD
    shares = Column(Integer, nullable=True)
    entry_price = Column(Float, nullable=True)
    stop_loss = Column(Float, nullable=True)
    target_price = Column(Float, nullable=True)

    # Status
    authorized = Column(Boolean, nullable=False, default=False)
    executed = Column(Boolean, nullable=False, default=False)
    execution_price = Column(Float, nullable=True)

    # Analysis summary
    conviction = Column(String, nullable=True)
    risk_reward_ratio = Column(Float, nullable=True)
    rationale = Column(String, nullable=True)

    __table_args__ = (
        Index("ix_trading_decisions_symbol_action", "symbol", "action", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<TradingDecision(id={self.id}, symbol={self.symbol}, action={self.action})>"
