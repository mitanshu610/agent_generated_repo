# =============================================================================
# orchestration/master_orchestrator.py
# =============================================================================
"""
Master Orchestrator for Trading Workflow.

Coordinates all agent teams through the complete trading analysis pipeline.
"""
import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from uuid import UUID

from config.logging import get_logger
from agents.analyst_team.orchestrator import AnalystTeamOrchestrator
from agents.researcher_team.orchestrator import ResearcherTeamOrchestrator
from agents.risk_team.orchestrator import RiskTeamOrchestrator
from agents.trader.trader_agent import TraderAgent
from agents.manager.manager_agent import ManagerAgent
from agents.execution.execution_agent import ExecutionAgent
from agents.execution.paper_broker import PaperBroker
from agents.base import AgentSignal


logger = get_logger(__name__)


@dataclass
class WorkflowState:
    """State tracking for the trading workflow."""

    session_id: UUID
    symbol: str
    request_id: str
    risk_profile: str = "neutral"
    model_provider: str = "openai"
    model_name: Optional[str] = None

    # Stage outputs
    analyst_outputs: Dict[str, Any] = field(default_factory=dict)
    researcher_output: Dict[str, Any] = field(default_factory=dict)
    risk_assessment: Dict[str, Any] = field(default_factory=dict)
    trading_proposal: Dict[str, Any] = field(default_factory=dict)
    authorization: Dict[str, Any] = field(default_factory=dict)
    execution_result: Dict[str, Any] = field(default_factory=dict)

    # Final results
    final_signal: Optional[str] = None
    final_confidence: Optional[float] = None

    # Timing
    start_time: float = field(default_factory=time.time)
    stage_times: Dict[str, float] = field(default_factory=dict)

    # Error tracking
    error: Optional[str] = None
    failed_stage: Optional[str] = None


@dataclass
class WorkflowResult:
    """Final result of the trading workflow."""

    session_id: UUID
    symbol: str
    success: bool
    signal: str
    confidence: float
    decision: Dict[str, Any]
    execution: Dict[str, Any]
    latency_ms: float
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": str(self.session_id),
            "symbol": self.symbol,
            "success": self.success,
            "signal": self.signal,
            "confidence": self.confidence,
            "decision": self.decision,
            "execution": self.execution,
            "latency_ms": self.latency_ms,
            "error": self.error,
        }


class MasterOrchestrator:
    """
    Master orchestrator for the complete trading workflow.

    Coordinates the following stages:
    1. Analyst Team: Parallel analysis (fundamentals, sentiment, news, technical)
    2. Researcher Team: Bull/bear debate and consensus
    3. Risk Team: Risk assessment based on profile
    4. Trader Agent: Generate trading proposal
    5. Manager Agent: Authorize or reject trade
    6. Execution Agent: Execute authorized trades
    """

    def __init__(
        self,
        broker: Optional[PaperBroker] = None,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        """
        Initialize the master orchestrator.

        Args:
            broker: Paper broker for execution (shared across sessions)
            model_provider: LLM provider to use
            model_name: Specific model name
        """
        self.broker = broker or PaperBroker()
        self.model_provider = model_provider
        self.model_name = model_name

        # Initialize team orchestrators
        self.analyst_team = AnalystTeamOrchestrator(
            model_provider=model_provider,
            model_name=model_name,
        )
        self.researcher_team = ResearcherTeamOrchestrator(
            model_provider=model_provider,
            model_name=model_name,
        )
        self.risk_team = RiskTeamOrchestrator(
            model_provider=model_provider,
            model_name=model_name,
        )
        self.trader = TraderAgent(
            model_provider=model_provider,
            model_name=model_name,
        )
        self.manager = ManagerAgent(
            model_provider=model_provider,
            model_name=model_name,
        )
        self.executor = ExecutionAgent(
            broker=self.broker,
            model_provider=model_provider,
            model_name=model_name,
        )

    async def run_workflow(
        self,
        symbol: str,
        session_id: UUID,
        request_id: str,
        risk_profile: str = "neutral",
        execute_trades: bool = True,
    ) -> WorkflowResult:
        """
        Run the complete trading workflow.

        Args:
            symbol: Stock symbol to analyze
            session_id: Unique session identifier
            request_id: Request tracking ID
            risk_profile: Risk profile (aggressive, neutral, conservative)
            execute_trades: Whether to execute authorized trades

        Returns:
            WorkflowResult with final decision and execution details
        """
        state = WorkflowState(
            session_id=session_id,
            symbol=symbol.upper(),
            request_id=request_id,
            risk_profile=risk_profile,
            model_provider=self.model_provider,
            model_name=self.model_name,
        )

        logger.info(
            "workflow_started",
            session_id=str(session_id),
            symbol=symbol,
            request_id=request_id,
            risk_profile=risk_profile,
        )

        try:
            # Stage 1: Analyst Team
            state = await self._run_analyst_stage(state)
            if state.error:
                return self._create_error_result(state)

            # Stage 2: Researcher Team
            state = await self._run_researcher_stage(state)
            if state.error:
                return self._create_error_result(state)

            # Stage 3: Risk Team
            state = await self._run_risk_stage(state)
            if state.error:
                return self._create_error_result(state)

            # Stage 4: Trader Agent
            state = await self._run_trader_stage(state)
            if state.error:
                return self._create_error_result(state)

            # Stage 5: Manager Agent
            state = await self._run_manager_stage(state)
            if state.error:
                return self._create_error_result(state)

            # Stage 6: Execution Agent (if enabled)
            if execute_trades:
                state = await self._run_execution_stage(state)
                if state.error:
                    return self._create_error_result(state)

            # Calculate final results
            latency_ms = (time.time() - state.start_time) * 1000

            result = WorkflowResult(
                session_id=session_id,
                symbol=symbol,
                success=True,
                signal=state.final_signal or "HOLD",
                confidence=state.final_confidence or 0.0,
                decision=self._build_decision_summary(state),
                execution=state.execution_result,
                latency_ms=latency_ms,
            )

            logger.info(
                "workflow_completed",
                session_id=str(session_id),
                symbol=symbol,
                signal=result.signal,
                confidence=result.confidence,
                latency_ms=latency_ms,
            )

            return result

        except Exception as e:
            logger.error(
                "workflow_failed",
                session_id=str(session_id),
                symbol=symbol,
                error=str(e),
                exc_info=True,
            )
            state.error = str(e)
            state.failed_stage = "unknown"
            return self._create_error_result(state)

    async def _run_analyst_stage(self, state: WorkflowState) -> WorkflowState:
        """Run the analyst team stage."""
        stage_start = time.time()

        try:
            logger.info(
                "stage_started",
                stage="analyst",
                session_id=str(state.session_id),
                symbol=state.symbol,
            )

            result = await self.analyst_team.run(
                symbol=state.symbol,
                request_id=state.request_id,
            )

            state.analyst_outputs = {
                "summary": result.analysis,
                "signal": result.signal.value,
                "confidence": result.confidence,
                "individual_outputs": result.data.get("individual_outputs", {}),
                "aggregated": result.data.get("aggregated", {}),
            }

            state.stage_times["analyst"] = time.time() - stage_start

            logger.info(
                "stage_completed",
                stage="analyst",
                session_id=str(state.session_id),
                duration_ms=(time.time() - stage_start) * 1000,
            )

        except Exception as e:
            logger.error(
                "stage_failed",
                stage="analyst",
                session_id=str(state.session_id),
                error=str(e),
            )
            state.error = str(e)
            state.failed_stage = "analyst"

        return state

    async def _run_researcher_stage(self, state: WorkflowState) -> WorkflowState:
        """Run the researcher team stage."""
        stage_start = time.time()

        try:
            logger.info(
                "stage_started",
                stage="researcher",
                session_id=str(state.session_id),
                symbol=state.symbol,
            )

            result = await self.researcher_team.run(
                symbol=state.symbol,
                analyst_outputs=state.analyst_outputs,
                request_id=state.request_id,
            )

            state.researcher_output = {
                "consensus": result.analysis,
                "signal": result.signal.value,
                "confidence": result.confidence,
                "bull_case": result.data.get("bull_case", {}),
                "bear_case": result.data.get("bear_case", {}),
                "discussion": result.data.get("discussion", {}),
            }

            state.stage_times["researcher"] = time.time() - stage_start

            logger.info(
                "stage_completed",
                stage="researcher",
                session_id=str(state.session_id),
                duration_ms=(time.time() - stage_start) * 1000,
            )

        except Exception as e:
            logger.error(
                "stage_failed",
                stage="researcher",
                session_id=str(state.session_id),
                error=str(e),
            )
            state.error = str(e)
            state.failed_stage = "researcher"

        return state

    async def _run_risk_stage(self, state: WorkflowState) -> WorkflowState:
        """Run the risk team stage."""
        stage_start = time.time()

        try:
            logger.info(
                "stage_started",
                stage="risk",
                session_id=str(state.session_id),
                symbol=state.symbol,
                risk_profile=state.risk_profile,
            )

            result = await self.risk_team.run(
                symbol=state.symbol,
                analyst_outputs=state.analyst_outputs,
                researcher_output=state.researcher_output,
                risk_profile=state.risk_profile,
                request_id=state.request_id,
            )

            state.risk_assessment = {
                "assessment": result.analysis,
                "signal": result.signal.value,
                "confidence": result.confidence,
                "risk_score": result.data.get("risk_score"),
                "position_sizing": result.data.get("position_sizing", {}),
                "risk_limits": result.data.get("risk_limits", {}),
                "warnings": result.data.get("warnings", []),
            }

            state.stage_times["risk"] = time.time() - stage_start

            logger.info(
                "stage_completed",
                stage="risk",
                session_id=str(state.session_id),
                duration_ms=(time.time() - stage_start) * 1000,
            )

        except Exception as e:
            logger.error(
                "stage_failed",
                stage="risk",
                session_id=str(state.session_id),
                error=str(e),
            )
            state.error = str(e)
            state.failed_stage = "risk"

        return state

    async def _run_trader_stage(self, state: WorkflowState) -> WorkflowState:
        """Run the trader agent stage."""
        stage_start = time.time()

        try:
            logger.info(
                "stage_started",
                stage="trader",
                session_id=str(state.session_id),
                symbol=state.symbol,
            )

            result = await self.trader.run({
                "symbol": state.symbol,
                "analyst_outputs": state.analyst_outputs,
                "researcher_output": state.researcher_output,
                "risk_assessment": state.risk_assessment,
                "request_id": state.request_id,
            })

            proposal = result.data.get("proposal", {})
            state.trading_proposal = {
                "proposal": proposal,
                "signal": result.signal.value,
                "confidence": result.confidence,
                "rationale": result.reasoning,
            }

            # Set preliminary final signal from proposal
            state.final_signal = proposal.get("action", "HOLD")
            state.final_confidence = proposal.get("confidence", 0.0)

            state.stage_times["trader"] = time.time() - stage_start

            logger.info(
                "stage_completed",
                stage="trader",
                session_id=str(state.session_id),
                action=proposal.get("action"),
                duration_ms=(time.time() - stage_start) * 1000,
            )

        except Exception as e:
            logger.error(
                "stage_failed",
                stage="trader",
                session_id=str(state.session_id),
                error=str(e),
            )
            state.error = str(e)
            state.failed_stage = "trader"

        return state

    async def _run_manager_stage(self, state: WorkflowState) -> WorkflowState:
        """Run the manager agent stage."""
        stage_start = time.time()

        try:
            logger.info(
                "stage_started",
                stage="manager",
                session_id=str(state.session_id),
                symbol=state.symbol,
            )

            # Get portfolio status for manager review
            portfolio = await self.broker.get_portfolio_value()

            result = await self.manager.run({
                "proposal": state.trading_proposal.get("proposal", {}),
                "risk_assessment": state.risk_assessment,
                "portfolio": portfolio,
                "request_id": state.request_id,
            })

            decision = result.data.get("decision", {})
            state.authorization = {
                "decision": decision,
                "status": decision.get("status", "REJECTED"),
                "rationale": result.reasoning,
            }

            state.stage_times["manager"] = time.time() - stage_start

            logger.info(
                "stage_completed",
                stage="manager",
                session_id=str(state.session_id),
                status=decision.get("status"),
                duration_ms=(time.time() - stage_start) * 1000,
            )

        except Exception as e:
            logger.error(
                "stage_failed",
                stage="manager",
                session_id=str(state.session_id),
                error=str(e),
            )
            state.error = str(e)
            state.failed_stage = "manager"

        return state

    async def _run_execution_stage(self, state: WorkflowState) -> WorkflowState:
        """Run the execution agent stage."""
        stage_start = time.time()

        try:
            logger.info(
                "stage_started",
                stage="execution",
                session_id=str(state.session_id),
                symbol=state.symbol,
            )

            result = await self.executor.run({
                "authorization": state.authorization,
                "request_id": state.request_id,
            })

            state.execution_result = {
                "executed": result.data.get("executed", False),
                "order": result.data.get("order"),
                "portfolio": result.data.get("portfolio"),
                "reason": result.data.get("reason"),
            }

            # Update final signal based on execution
            if result.data.get("executed"):
                state.final_signal = result.signal.value
                state.final_confidence = result.confidence

            state.stage_times["execution"] = time.time() - stage_start

            logger.info(
                "stage_completed",
                stage="execution",
                session_id=str(state.session_id),
                executed=result.data.get("executed"),
                duration_ms=(time.time() - stage_start) * 1000,
            )

        except Exception as e:
            logger.error(
                "stage_failed",
                stage="execution",
                session_id=str(state.session_id),
                error=str(e),
            )
            state.error = str(e)
            state.failed_stage = "execution"

        return state

    def _build_decision_summary(self, state: WorkflowState) -> Dict[str, Any]:
        """Build a summary of the trading decision."""
        proposal = state.trading_proposal.get("proposal", {})
        authorization = state.authorization.get("decision", {})

        return {
            "action": proposal.get("action", "HOLD"),
            "symbol": state.symbol,
            "shares": proposal.get("shares"),
            "entry_price": proposal.get("entry_price"),
            "stop_loss": proposal.get("stop_loss"),
            "target_price": proposal.get("target_price"),
            "conviction": proposal.get("conviction"),
            "risk_reward_ratio": proposal.get("risk_reward_ratio"),
            "authorized": authorization.get("status") == "APPROVED",
            "authorization_status": authorization.get("status"),
            "stage_times": state.stage_times,
        }

    def _create_error_result(self, state: WorkflowState) -> WorkflowResult:
        """Create an error result from failed state."""
        latency_ms = (time.time() - state.start_time) * 1000

        return WorkflowResult(
            session_id=state.session_id,
            symbol=state.symbol,
            success=False,
            signal="HOLD",
            confidence=0.0,
            decision={
                "action": "HOLD",
                "reason": "workflow_error",
                "failed_stage": state.failed_stage,
            },
            execution={
                "executed": False,
                "reason": "error",
            },
            latency_ms=latency_ms,
            error=state.error,
        )

    async def get_portfolio_status(self) -> Dict[str, Any]:
        """Get current portfolio status."""
        return await self.broker.get_portfolio_value()

    async def analyze_only(
        self,
        symbol: str,
        request_id: str,
    ) -> Dict[str, Any]:
        """
        Run analysis only without execution.

        Useful for getting recommendations without trading.
        """
        # Run analyst team
        analyst_result = await self.analyst_team.run(
            symbol=symbol,
            request_id=request_id,
        )

        # Run researcher team
        researcher_result = await self.researcher_team.run(
            symbol=symbol,
            analyst_outputs={
                "summary": analyst_result.analysis,
                "signal": analyst_result.signal.value,
                "confidence": analyst_result.confidence,
            },
            request_id=request_id,
        )

        return {
            "symbol": symbol,
            "analyst_summary": analyst_result.analysis,
            "analyst_signal": analyst_result.signal.value,
            "analyst_confidence": analyst_result.confidence,
            "researcher_consensus": researcher_result.analysis,
            "researcher_signal": researcher_result.signal.value,
            "researcher_confidence": researcher_result.confidence,
            "recommendation": researcher_result.signal.value,
        }
