# =============================================================================
# orchestration/temporal/workflows.py
# =============================================================================
"""
Temporal workflows for trading orchestration.

Provides durable execution of the trading workflow with automatic
retry handling and state persistence.
"""
import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, Dict, Optional

from temporalio import workflow
from temporalio.common import RetryPolicy

from orchestration.temporal.constants import (
    ANALYST_ACTIVITY_TIMEOUT,
    RESEARCHER_ACTIVITY_TIMEOUT,
    RISK_ACTIVITY_TIMEOUT,
    TRADER_ACTIVITY_TIMEOUT,
    MANAGER_ACTIVITY_TIMEOUT,
    EXECUTION_ACTIVITY_TIMEOUT,
    MAX_RETRY_ATTEMPTS,
    INITIAL_RETRY_INTERVAL_SECONDS,
    MAX_RETRY_INTERVAL_SECONDS,
    BACKOFF_COEFFICIENT,
)


# Import activity stubs
with workflow.unsafe.imports_passed_through():
    from orchestration.temporal.activities import (
        run_analyst_team,
        run_researcher_team,
        run_risk_assessment,
        create_trading_proposal,
        authorize_trade,
        execute_trade,
        get_portfolio_status,
        AnalystInput,
        ResearcherInput,
        RiskInput,
        TraderInput,
        ManagerInput,
        ExecutionInput,
    )


# =============================================================================
# Workflow Input/Output
# =============================================================================

@dataclass
class TradingWorkflowInput:
    """Input for trading workflow."""
    symbol: str
    session_id: str
    request_id: str
    risk_profile: str = "neutral"
    execute_trades: bool = True
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class TradingWorkflowOutput:
    """Output from trading workflow."""
    session_id: str
    symbol: str
    success: bool
    signal: str
    confidence: float
    decision: Dict[str, Any]
    execution: Dict[str, Any]
    latency_ms: float
    error: Optional[str] = None

    # Stage outputs for persistence
    analyst_outputs: Dict[str, Any] = field(default_factory=dict)
    researcher_output: Dict[str, Any] = field(default_factory=dict)
    risk_assessment: Dict[str, Any] = field(default_factory=dict)
    trading_proposal: Dict[str, Any] = field(default_factory=dict)
    authorization: Dict[str, Any] = field(default_factory=dict)


# =============================================================================
# Trading Workflow
# =============================================================================

@workflow.defn
class TradingWorkflow:
    """
    Durable trading workflow.

    Executes the complete trading pipeline with automatic retry
    handling and state persistence through Temporal.

    Stages:
    1. Analyst Team: Parallel analysis
    2. Researcher Team: Bull/bear debate
    3. Risk Team: Risk assessment
    4. Trader Agent: Generate proposal
    5. Manager Agent: Authorization
    6. Execution Agent: Execute trade
    """

    def __init__(self):
        self._current_stage = "initialized"
        self._analyst_outputs: Dict[str, Any] = {}
        self._researcher_output: Dict[str, Any] = {}
        self._risk_assessment: Dict[str, Any] = {}
        self._trading_proposal: Dict[str, Any] = {}
        self._authorization: Dict[str, Any] = {}
        self._execution_result: Dict[str, Any] = {}

    @workflow.run
    async def run(self, input: TradingWorkflowInput) -> TradingWorkflowOutput:
        """Execute the trading workflow."""
        start_time = workflow.now()

        # Default retry policy for activities
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=INITIAL_RETRY_INTERVAL_SECONDS),
            maximum_interval=timedelta(seconds=MAX_RETRY_INTERVAL_SECONDS),
            backoff_coefficient=BACKOFF_COEFFICIENT,
            maximum_attempts=MAX_RETRY_ATTEMPTS,
        )

        try:
            # Stage 1: Analyst Team
            self._current_stage = "analyst"
            analyst_result = await workflow.execute_activity(
                run_analyst_team,
                AnalystInput(
                    symbol=input.symbol,
                    request_id=input.request_id,
                    model_provider=input.model_provider,
                    model_name=input.model_name,
                ),
                start_to_close_timeout=timedelta(seconds=ANALYST_ACTIVITY_TIMEOUT),
                retry_policy=retry_policy,
            )

            self._analyst_outputs = {
                "summary": analyst_result.summary,
                "signal": analyst_result.signal,
                "confidence": analyst_result.confidence,
                "individual_outputs": analyst_result.individual_outputs,
                "aggregated": analyst_result.aggregated,
            }

            # Stage 2: Researcher Team
            self._current_stage = "researcher"
            researcher_result = await workflow.execute_activity(
                run_researcher_team,
                ResearcherInput(
                    symbol=input.symbol,
                    analyst_outputs=self._analyst_outputs,
                    request_id=input.request_id,
                    model_provider=input.model_provider,
                    model_name=input.model_name,
                ),
                start_to_close_timeout=timedelta(seconds=RESEARCHER_ACTIVITY_TIMEOUT),
                retry_policy=retry_policy,
            )

            self._researcher_output = {
                "consensus": researcher_result.consensus,
                "signal": researcher_result.signal,
                "confidence": researcher_result.confidence,
                "bull_case": researcher_result.bull_case,
                "bear_case": researcher_result.bear_case,
                "discussion": researcher_result.discussion,
            }

            # Stage 3: Risk Team
            self._current_stage = "risk"
            risk_result = await workflow.execute_activity(
                run_risk_assessment,
                RiskInput(
                    symbol=input.symbol,
                    analyst_outputs=self._analyst_outputs,
                    researcher_output=self._researcher_output,
                    risk_profile=input.risk_profile,
                    request_id=input.request_id,
                    model_provider=input.model_provider,
                    model_name=input.model_name,
                ),
                start_to_close_timeout=timedelta(seconds=RISK_ACTIVITY_TIMEOUT),
                retry_policy=retry_policy,
            )

            self._risk_assessment = {
                "assessment": risk_result.assessment,
                "signal": risk_result.signal,
                "confidence": risk_result.confidence,
                "risk_score": risk_result.risk_score,
                "position_sizing": risk_result.position_sizing,
                "risk_limits": risk_result.risk_limits,
                "warnings": risk_result.warnings,
            }

            # Stage 4: Trader Agent
            self._current_stage = "trader"
            trader_result = await workflow.execute_activity(
                create_trading_proposal,
                TraderInput(
                    symbol=input.symbol,
                    analyst_outputs=self._analyst_outputs,
                    researcher_output=self._researcher_output,
                    risk_assessment=self._risk_assessment,
                    request_id=input.request_id,
                    model_provider=input.model_provider,
                    model_name=input.model_name,
                ),
                start_to_close_timeout=timedelta(seconds=TRADER_ACTIVITY_TIMEOUT),
                retry_policy=retry_policy,
            )

            self._trading_proposal = {
                "proposal": trader_result.proposal,
                "signal": trader_result.signal,
                "confidence": trader_result.confidence,
                "rationale": trader_result.rationale,
            }

            # Stage 5: Manager Agent
            self._current_stage = "manager"

            # Get portfolio status first
            portfolio = await workflow.execute_activity(
                get_portfolio_status,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry_policy,
            )

            manager_result = await workflow.execute_activity(
                authorize_trade,
                ManagerInput(
                    proposal=trader_result.proposal,
                    risk_assessment=self._risk_assessment,
                    portfolio=portfolio,
                    request_id=input.request_id,
                    model_provider=input.model_provider,
                    model_name=input.model_name,
                ),
                start_to_close_timeout=timedelta(seconds=MANAGER_ACTIVITY_TIMEOUT),
                retry_policy=retry_policy,
            )

            self._authorization = {
                "decision": manager_result.decision,
                "status": manager_result.status,
                "rationale": manager_result.rationale,
            }

            # Stage 6: Execution (if enabled)
            if input.execute_trades:
                self._current_stage = "execution"
                execution_result = await workflow.execute_activity(
                    execute_trade,
                    ExecutionInput(
                        authorization=self._authorization,
                        request_id=input.request_id,
                        model_provider=input.model_provider,
                        model_name=input.model_name,
                    ),
                    start_to_close_timeout=timedelta(seconds=EXECUTION_ACTIVITY_TIMEOUT),
                    retry_policy=retry_policy,
                )

                self._execution_result = {
                    "executed": execution_result.executed,
                    "order": execution_result.order,
                    "portfolio": execution_result.portfolio,
                    "reason": execution_result.reason,
                }
            else:
                self._execution_result = {
                    "executed": False,
                    "reason": "execution_disabled",
                }

            # Calculate results
            self._current_stage = "completed"
            latency_ms = (workflow.now() - start_time).total_seconds() * 1000

            # Determine final signal
            final_signal = trader_result.proposal.get("action", "HOLD")
            final_confidence = trader_result.confidence

            return TradingWorkflowOutput(
                session_id=input.session_id,
                symbol=input.symbol,
                success=True,
                signal=final_signal,
                confidence=final_confidence,
                decision=self._build_decision_summary(trader_result.proposal),
                execution=self._execution_result,
                latency_ms=latency_ms,
                analyst_outputs=self._analyst_outputs,
                researcher_output=self._researcher_output,
                risk_assessment=self._risk_assessment,
                trading_proposal=self._trading_proposal,
                authorization=self._authorization,
            )

        except Exception as e:
            self._current_stage = "failed"
            latency_ms = (workflow.now() - start_time).total_seconds() * 1000

            return TradingWorkflowOutput(
                session_id=input.session_id,
                symbol=input.symbol,
                success=False,
                signal="HOLD",
                confidence=0.0,
                decision={"action": "HOLD", "reason": "workflow_error"},
                execution={"executed": False, "reason": "error"},
                latency_ms=latency_ms,
                error=str(e),
                analyst_outputs=self._analyst_outputs,
                researcher_output=self._researcher_output,
                risk_assessment=self._risk_assessment,
                trading_proposal=self._trading_proposal,
                authorization=self._authorization,
            )

    def _build_decision_summary(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        """Build a summary of the trading decision."""
        authorization_status = self._authorization.get("status", "UNKNOWN")

        return {
            "action": proposal.get("action", "HOLD"),
            "symbol": proposal.get("symbol"),
            "shares": proposal.get("shares"),
            "entry_price": proposal.get("entry_price"),
            "stop_loss": proposal.get("stop_loss"),
            "target_price": proposal.get("target_price"),
            "conviction": proposal.get("conviction"),
            "risk_reward_ratio": proposal.get("risk_reward_ratio"),
            "authorized": authorization_status == "APPROVED",
            "authorization_status": authorization_status,
        }

    @workflow.query
    def get_current_stage(self) -> str:
        """Query the current workflow stage."""
        return self._current_stage

    @workflow.query
    def get_analyst_outputs(self) -> Dict[str, Any]:
        """Query analyst outputs."""
        return self._analyst_outputs

    @workflow.query
    def get_researcher_output(self) -> Dict[str, Any]:
        """Query researcher output."""
        return self._researcher_output

    @workflow.query
    def get_risk_assessment(self) -> Dict[str, Any]:
        """Query risk assessment."""
        return self._risk_assessment

    @workflow.query
    def get_trading_proposal(self) -> Dict[str, Any]:
        """Query trading proposal."""
        return self._trading_proposal

    @workflow.query
    def get_authorization(self) -> Dict[str, Any]:
        """Query authorization decision."""
        return self._authorization


# =============================================================================
# Analysis-Only Workflow
# =============================================================================

@dataclass
class AnalysisWorkflowInput:
    """Input for analysis-only workflow."""
    symbol: str
    request_id: str
    model_provider: str = "openai"
    model_name: Optional[str] = None


@dataclass
class AnalysisWorkflowOutput:
    """Output from analysis-only workflow."""
    symbol: str
    analyst_summary: str
    analyst_signal: str
    analyst_confidence: float
    researcher_consensus: str
    researcher_signal: str
    researcher_confidence: float
    recommendation: str
    latency_ms: float


@workflow.defn
class AnalysisWorkflow:
    """
    Analysis-only workflow (no trading).

    Runs analyst and researcher teams to generate
    recommendations without executing trades.
    """

    @workflow.run
    async def run(self, input: AnalysisWorkflowInput) -> AnalysisWorkflowOutput:
        """Execute the analysis workflow."""
        start_time = workflow.now()

        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=INITIAL_RETRY_INTERVAL_SECONDS),
            maximum_interval=timedelta(seconds=MAX_RETRY_INTERVAL_SECONDS),
            backoff_coefficient=BACKOFF_COEFFICIENT,
            maximum_attempts=MAX_RETRY_ATTEMPTS,
        )

        # Run analyst team
        analyst_result = await workflow.execute_activity(
            run_analyst_team,
            AnalystInput(
                symbol=input.symbol,
                request_id=input.request_id,
                model_provider=input.model_provider,
                model_name=input.model_name,
            ),
            start_to_close_timeout=timedelta(seconds=ANALYST_ACTIVITY_TIMEOUT),
            retry_policy=retry_policy,
        )

        analyst_outputs = {
            "summary": analyst_result.summary,
            "signal": analyst_result.signal,
            "confidence": analyst_result.confidence,
        }

        # Run researcher team
        researcher_result = await workflow.execute_activity(
            run_researcher_team,
            ResearcherInput(
                symbol=input.symbol,
                analyst_outputs=analyst_outputs,
                request_id=input.request_id,
                model_provider=input.model_provider,
                model_name=input.model_name,
            ),
            start_to_close_timeout=timedelta(seconds=RESEARCHER_ACTIVITY_TIMEOUT),
            retry_policy=retry_policy,
        )

        latency_ms = (workflow.now() - start_time).total_seconds() * 1000

        return AnalysisWorkflowOutput(
            symbol=input.symbol,
            analyst_summary=analyst_result.summary,
            analyst_signal=analyst_result.signal,
            analyst_confidence=analyst_result.confidence,
            researcher_consensus=researcher_result.consensus,
            researcher_signal=researcher_result.signal,
            researcher_confidence=researcher_result.confidence,
            recommendation=researcher_result.signal,
            latency_ms=latency_ms,
        )
