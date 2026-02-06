# =============================================================================
# orchestration/temporal/activities.py
# =============================================================================
"""
Temporal activities for trading orchestration.

Each activity represents a discrete step in the trading workflow.
"""
from dataclasses import dataclass
from typing import Any, Dict, Optional
from uuid import UUID

from temporalio import activity

from config.logging import get_logger
from agents.analyst_team.orchestrator import AnalystTeamOrchestrator
from agents.researcher_team.orchestrator import ResearcherTeamOrchestrator
from agents.risk_team.orchestrator import RiskTeamOrchestrator
from agents.trader.trader_agent import TraderAgent
from agents.manager.manager_agent import ManagerAgent
from agents.execution.execution_agent import ExecutionAgent
from agents.execution.paper_broker import PaperBroker


logger = get_logger(__name__)


# Shared broker instance for the worker
_broker: Optional[PaperBroker] = None


def get_broker() -> PaperBroker:
    """Get or create the shared paper broker."""
    global _broker
    if _broker is None:
        _broker = PaperBroker()
    return _broker


# =============================================================================
# Activity Input/Output Dataclasses
# =============================================================================

@dataclass
class AnalystInput:
    """Input for analyst team activity."""
    symbol: str
    request_id: str
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class AnalystOutput:
    """Output from analyst team activity."""
    summary: str
    signal: str
    confidence: float
    individual_outputs: Dict[str, Any]
    aggregated: Dict[str, Any]


@dataclass
class ResearcherInput:
    """Input for researcher team activity."""
    symbol: str
    analyst_outputs: Dict[str, Any]
    request_id: str
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class ResearcherOutput:
    """Output from researcher team activity."""
    consensus: str
    signal: str
    confidence: float
    bull_case: Dict[str, Any]
    bear_case: Dict[str, Any]
    discussion: Dict[str, Any]


@dataclass
class RiskInput:
    """Input for risk team activity."""
    symbol: str
    analyst_outputs: Dict[str, Any]
    researcher_output: Dict[str, Any]
    risk_profile: str
    request_id: str
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class RiskOutput:
    """Output from risk team activity."""
    assessment: str
    signal: str
    confidence: float
    risk_score: float
    position_sizing: Dict[str, Any]
    risk_limits: Dict[str, Any]
    warnings: list


@dataclass
class TraderInput:
    """Input for trader agent activity."""
    symbol: str
    analyst_outputs: Dict[str, Any]
    researcher_output: Dict[str, Any]
    risk_assessment: Dict[str, Any]
    request_id: str
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class TraderOutput:
    """Output from trader agent activity."""
    proposal: Dict[str, Any]
    signal: str
    confidence: float
    rationale: str


@dataclass
class ManagerInput:
    """Input for manager agent activity."""
    proposal: Dict[str, Any]
    risk_assessment: Dict[str, Any]
    portfolio: Dict[str, Any]
    request_id: str
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class ManagerOutput:
    """Output from manager agent activity."""
    decision: Dict[str, Any]
    status: str
    rationale: str


@dataclass
class ExecutionInput:
    """Input for execution agent activity."""
    authorization: Dict[str, Any]
    request_id: str
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class ExecutionOutput:
    """Output from execution agent activity."""
    executed: bool
    order: Optional[Dict[str, Any]]
    portfolio: Optional[Dict[str, Any]]
    reason: Optional[str]


# =============================================================================
# Activities
# =============================================================================

@activity.defn
async def run_analyst_team(input: AnalystInput) -> AnalystOutput:
    """
    Run the analyst team to analyze a symbol.

    Executes all four analysts in parallel:
    - Fundamentals Analyst
    - Sentiment Analyst
    - News Analyst
    - Technical Analyst
    """
    logger.info(
        "activity_started",
        activity="run_analyst_team",
        symbol=input.symbol,
        request_id=input.request_id,
    )

    orchestrator = AnalystTeamOrchestrator(
        model_provider=input.model_provider,
        model_name=input.model_name,
    )

    result = await orchestrator.run(
        symbol=input.symbol,
        request_id=input.request_id,
    )

    logger.info(
        "activity_completed",
        activity="run_analyst_team",
        symbol=input.symbol,
        signal=result.signal.value,
    )

    return AnalystOutput(
        summary=result.analysis,
        signal=result.signal.value,
        confidence=result.confidence,
        individual_outputs=result.data.get("individual_outputs", {}),
        aggregated=result.data.get("aggregated", {}),
    )


@activity.defn
async def run_researcher_team(input: ResearcherInput) -> ResearcherOutput:
    """
    Run the researcher team to build bull/bear cases and reach consensus.
    """
    logger.info(
        "activity_started",
        activity="run_researcher_team",
        symbol=input.symbol,
        request_id=input.request_id,
    )

    orchestrator = ResearcherTeamOrchestrator(
        model_provider=input.model_provider,
        model_name=input.model_name,
    )

    result = await orchestrator.run(
        symbol=input.symbol,
        analyst_outputs=input.analyst_outputs,
        request_id=input.request_id,
    )

    logger.info(
        "activity_completed",
        activity="run_researcher_team",
        symbol=input.symbol,
        signal=result.signal.value,
    )

    return ResearcherOutput(
        consensus=result.analysis,
        signal=result.signal.value,
        confidence=result.confidence,
        bull_case=result.data.get("bull_case", {}),
        bear_case=result.data.get("bear_case", {}),
        discussion=result.data.get("discussion", {}),
    )


@activity.defn
async def run_risk_assessment(input: RiskInput) -> RiskOutput:
    """
    Run the risk team to assess trade risk.
    """
    logger.info(
        "activity_started",
        activity="run_risk_assessment",
        symbol=input.symbol,
        risk_profile=input.risk_profile,
        request_id=input.request_id,
    )

    orchestrator = RiskTeamOrchestrator(
        model_provider=input.model_provider,
        model_name=input.model_name,
    )

    result = await orchestrator.run(
        symbol=input.symbol,
        analyst_outputs=input.analyst_outputs,
        researcher_output=input.researcher_output,
        risk_profile=input.risk_profile,
        request_id=input.request_id,
    )

    logger.info(
        "activity_completed",
        activity="run_risk_assessment",
        symbol=input.symbol,
        risk_score=result.data.get("risk_score"),
    )

    return RiskOutput(
        assessment=result.analysis,
        signal=result.signal.value,
        confidence=result.confidence,
        risk_score=result.data.get("risk_score", 50.0),
        position_sizing=result.data.get("position_sizing", {}),
        risk_limits=result.data.get("risk_limits", {}),
        warnings=result.data.get("warnings", []),
    )


@activity.defn
async def create_trading_proposal(input: TraderInput) -> TraderOutput:
    """
    Create a trading proposal using the trader agent.
    """
    logger.info(
        "activity_started",
        activity="create_trading_proposal",
        symbol=input.symbol,
        request_id=input.request_id,
    )

    trader = TraderAgent(
        model_provider=input.model_provider,
        model_name=input.model_name,
    )

    result = await trader.run({
        "symbol": input.symbol,
        "analyst_outputs": input.analyst_outputs,
        "researcher_output": input.researcher_output,
        "risk_assessment": input.risk_assessment,
        "request_id": input.request_id,
    })

    proposal = result.data.get("proposal", {})

    logger.info(
        "activity_completed",
        activity="create_trading_proposal",
        symbol=input.symbol,
        action=proposal.get("action"),
    )

    return TraderOutput(
        proposal=proposal,
        signal=result.signal.value,
        confidence=result.confidence,
        rationale=result.reasoning,
    )


@activity.defn
async def authorize_trade(input: ManagerInput) -> ManagerOutput:
    """
    Get authorization decision from the manager agent.
    """
    logger.info(
        "activity_started",
        activity="authorize_trade",
        request_id=input.request_id,
    )

    manager = ManagerAgent(
        model_provider=input.model_provider,
        model_name=input.model_name,
    )

    result = await manager.run({
        "proposal": input.proposal,
        "risk_assessment": input.risk_assessment,
        "portfolio": input.portfolio,
        "request_id": input.request_id,
    })

    decision = result.data.get("decision", {})

    logger.info(
        "activity_completed",
        activity="authorize_trade",
        status=decision.get("status"),
    )

    return ManagerOutput(
        decision=decision,
        status=decision.get("status", "REJECTED"),
        rationale=result.reasoning,
    )


@activity.defn
async def execute_trade(input: ExecutionInput) -> ExecutionOutput:
    """
    Execute an authorized trade.
    """
    logger.info(
        "activity_started",
        activity="execute_trade",
        request_id=input.request_id,
    )

    broker = get_broker()
    executor = ExecutionAgent(
        broker=broker,
        model_provider=input.model_provider,
        model_name=input.model_name,
    )

    result = await executor.run({
        "authorization": input.authorization,
        "request_id": input.request_id,
    })

    logger.info(
        "activity_completed",
        activity="execute_trade",
        executed=result.data.get("executed"),
    )

    return ExecutionOutput(
        executed=result.data.get("executed", False),
        order=result.data.get("order"),
        portfolio=result.data.get("portfolio"),
        reason=result.data.get("reason"),
    )


@activity.defn
async def get_portfolio_status() -> Dict[str, Any]:
    """
    Get current portfolio status.
    """
    broker = get_broker()
    return await broker.get_portfolio_value()
