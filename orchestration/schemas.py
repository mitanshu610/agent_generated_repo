# =============================================================================
# orchestration/schemas.py
# =============================================================================
"""
Pydantic schemas for trading orchestration API.
"""
from enum import Enum
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field, ConfigDict


# =============================================================================
# Enums
# =============================================================================

class RiskProfileEnum(str, Enum):
    """Risk profile options."""
    AGGRESSIVE = "aggressive"
    NEUTRAL = "neutral"
    CONSERVATIVE = "conservative"


class SessionStatusEnum(str, Enum):
    """Session status options."""
    PENDING = "pending"
    ANALYZING = "analyzing"
    RESEARCHING = "researching"
    RISK_ASSESSMENT = "risk_assessment"
    PROPOSING = "proposing"
    AUTHORIZING = "authorizing"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"


class SignalEnum(str, Enum):
    """Trading signal options."""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class ActionEnum(str, Enum):
    """Trading action options."""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


# =============================================================================
# Request Schemas
# =============================================================================

class AnalyzeRequest(BaseModel):
    """Request to analyze a stock symbol."""
    symbol: str = Field(description="Stock symbol to analyze (e.g., AAPL)")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "symbol": "AAPL"
            }
        }
    )


class CreateSessionRequest(BaseModel):
    """Request to create a new trading session."""
    symbol: str = Field(description="Stock symbol to trade")
    risk_profile: RiskProfileEnum = Field(
        default=RiskProfileEnum.NEUTRAL,
        description="Risk profile for trading decisions"
    )
    execute_trades: bool = Field(
        default=True,
        description="Whether to execute authorized trades"
    )
    model_provider: Optional[str] = Field(
        default=None,
        description="LLM provider override (openai or anthropic)"
    )
    model_name: Optional[str] = Field(
        default=None,
        description="Specific model name override"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "symbol": "AAPL",
                "risk_profile": "neutral",
                "execute_trades": True
            }
        }
    )


# =============================================================================
# Response Data Schemas
# =============================================================================

class AnalystOutputData(BaseModel):
    """Analyst team output data."""
    summary: Optional[str] = Field(default=None, description="Analysis summary")
    signal: Optional[str] = Field(default=None, description="Recommended signal")
    confidence: Optional[float] = Field(default=None, description="Confidence score")
    individual_outputs: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Individual analyst outputs"
    )


class ResearcherOutputData(BaseModel):
    """Researcher team output data."""
    consensus: Optional[str] = Field(default=None, description="Consensus summary")
    signal: Optional[str] = Field(default=None, description="Recommended signal")
    confidence: Optional[float] = Field(default=None, description="Confidence score")
    bull_case: Optional[Dict[str, Any]] = Field(default=None, description="Bull case")
    bear_case: Optional[Dict[str, Any]] = Field(default=None, description="Bear case")


class RiskAssessmentData(BaseModel):
    """Risk assessment data."""
    assessment: Optional[str] = Field(default=None, description="Risk assessment")
    risk_score: Optional[float] = Field(default=None, description="Risk score 0-100")
    position_sizing: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Position sizing recommendations"
    )
    warnings: Optional[List[str]] = Field(default=None, description="Risk warnings")


class TradingProposalData(BaseModel):
    """Trading proposal data."""
    action: ActionEnum = Field(description="Proposed action")
    symbol: str = Field(description="Stock symbol")
    shares: Optional[int] = Field(default=None, description="Number of shares")
    entry_price: Optional[float] = Field(default=None, description="Entry price")
    stop_loss: Optional[float] = Field(default=None, description="Stop loss price")
    target_price: Optional[float] = Field(default=None, description="Target price")
    conviction: Optional[str] = Field(default=None, description="Conviction level")
    risk_reward_ratio: Optional[float] = Field(
        default=None,
        description="Risk/reward ratio"
    )
    rationale: Optional[str] = Field(default=None, description="Proposal rationale")


class AuthorizationData(BaseModel):
    """Authorization decision data."""
    status: str = Field(description="Authorization status (APPROVED/REJECTED/MODIFIED)")
    rationale: Optional[str] = Field(default=None, description="Decision rationale")
    modified_proposal: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Modified proposal if status is MODIFIED"
    )


class ExecutionData(BaseModel):
    """Execution result data."""
    executed: bool = Field(description="Whether trade was executed")
    order_id: Optional[str] = Field(default=None, description="Order ID if executed")
    fill_price: Optional[float] = Field(default=None, description="Fill price")
    reason: Optional[str] = Field(default=None, description="Reason if not executed")


class PortfolioData(BaseModel):
    """Portfolio status data."""
    cash: float = Field(description="Available cash")
    positions_value: float = Field(description="Total positions value")
    total_value: float = Field(description="Total portfolio value")
    total_return: float = Field(description="Total return percentage")
    positions: Dict[str, Any] = Field(
        default_factory=dict,
        description="Current positions"
    )


class DecisionSummaryData(BaseModel):
    """Decision summary data."""
    action: ActionEnum = Field(description="Final action")
    symbol: str = Field(description="Stock symbol")
    shares: Optional[int] = Field(default=None, description="Number of shares")
    entry_price: Optional[float] = Field(default=None, description="Entry price")
    stop_loss: Optional[float] = Field(default=None, description="Stop loss")
    target_price: Optional[float] = Field(default=None, description="Target price")
    conviction: Optional[str] = Field(default=None, description="Conviction level")
    authorized: bool = Field(description="Whether trade was authorized")
    authorization_status: Optional[str] = Field(
        default=None,
        description="Authorization status"
    )


class SessionData(BaseModel):
    """Trading session data."""
    id: str = Field(description="Session ID")
    symbol: str = Field(description="Stock symbol")
    status: SessionStatusEnum = Field(description="Session status")
    risk_profile: str = Field(description="Risk profile used")
    final_signal: Optional[str] = Field(default=None, description="Final signal")
    final_confidence: Optional[float] = Field(
        default=None,
        description="Final confidence"
    )
    latency_ms: Optional[float] = Field(default=None, description="Total latency")
    error_message: Optional[str] = Field(default=None, description="Error if failed")
    created_at: int = Field(description="Creation timestamp")

    model_config = ConfigDict(from_attributes=True)


class SessionDetailData(BaseModel):
    """Detailed trading session data."""
    id: str = Field(description="Session ID")
    symbol: str = Field(description="Stock symbol")
    status: SessionStatusEnum = Field(description="Session status")
    risk_profile: str = Field(description="Risk profile used")
    model_provider: Optional[str] = Field(default=None, description="LLM provider")
    model_name: Optional[str] = Field(default=None, description="Model name")

    # Stage outputs
    analyst_outputs: Optional[AnalystOutputData] = Field(
        default=None,
        description="Analyst team outputs"
    )
    researcher_output: Optional[ResearcherOutputData] = Field(
        default=None,
        description="Researcher team output"
    )
    risk_assessment: Optional[RiskAssessmentData] = Field(
        default=None,
        description="Risk assessment"
    )
    trading_proposal: Optional[TradingProposalData] = Field(
        default=None,
        description="Trading proposal"
    )
    authorization: Optional[AuthorizationData] = Field(
        default=None,
        description="Authorization decision"
    )
    execution_result: Optional[ExecutionData] = Field(
        default=None,
        description="Execution result"
    )

    # Final results
    final_signal: Optional[str] = Field(default=None, description="Final signal")
    final_confidence: Optional[float] = Field(
        default=None,
        description="Final confidence"
    )
    latency_ms: Optional[float] = Field(default=None, description="Total latency")
    error_message: Optional[str] = Field(default=None, description="Error if failed")
    created_at: int = Field(description="Creation timestamp")
    updated_at: int = Field(description="Last update timestamp")

    model_config = ConfigDict(from_attributes=True)


class AnalysisResultData(BaseModel):
    """Analysis-only result data."""
    symbol: str = Field(description="Analyzed symbol")
    analyst_summary: str = Field(description="Analyst team summary")
    analyst_signal: str = Field(description="Analyst signal")
    analyst_confidence: float = Field(description="Analyst confidence")
    researcher_consensus: str = Field(description="Researcher consensus")
    researcher_signal: str = Field(description="Researcher signal")
    researcher_confidence: float = Field(description="Researcher confidence")
    recommendation: str = Field(description="Final recommendation")


class SessionListData(BaseModel):
    """Session list with pagination."""
    sessions: List[SessionData] = Field(description="List of sessions")
    total: int = Field(description="Total count")
    limit: int = Field(description="Page size")
    offset: int = Field(description="Page offset")


# =============================================================================
# Response Wrapper Schemas
# =============================================================================

class AnalyzeResponse(BaseModel):
    """Response for analysis request."""
    success: bool = Field(description="Request success status")
    data: AnalysisResultData = Field(description="Analysis result data")
    message: str = Field(description="Status message")


class SessionResponse(BaseModel):
    """Response for session creation."""
    success: bool = Field(description="Request success status")
    data: Dict[str, Any] = Field(description="Session data with result")
    message: str = Field(description="Status message")


class SessionDetailResponse(BaseModel):
    """Response for session detail."""
    success: bool = Field(description="Request success status")
    data: SessionDetailData = Field(description="Detailed session data")
    message: str = Field(description="Status message")


class SessionListResponse(BaseModel):
    """Response for session list."""
    success: bool = Field(description="Request success status")
    data: SessionListData = Field(description="Session list with pagination")
    message: str = Field(description="Status message")


class PortfolioResponse(BaseModel):
    """Response for portfolio status."""
    success: bool = Field(description="Request success status")
    data: PortfolioData = Field(description="Portfolio data")
    message: str = Field(description="Status message")


class ErrorResponse(BaseModel):
    """Error response schema."""
    success: bool = Field(default=False, description="Always false for errors")
    error: str = Field(description="Error message")
    detail: Optional[str] = Field(default=None, description="Error details")
