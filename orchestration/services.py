# =============================================================================
# orchestration/services.py
# =============================================================================
"""
Services for trading orchestration.
"""
import uuid
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import uuid6

from config.logging import get_logger
from config.settings import loaded_config
from orchestration.dao import TradingSessionDAO, TradingDecisionDAO
from orchestration.master_orchestrator import MasterOrchestrator
from orchestration.schemas import RiskProfileEnum
from utils.connection_handler import ConnectionHandler, get_connection_handler_for_app


logger = get_logger(__name__)


class TradingService:
    """
    Service for managing trading sessions and orchestration.
    """

    def __init__(self, connection_handler: ConnectionHandler):
        """Initialize service with connection handler."""
        self.connection_handler = connection_handler
        self.session_dao = TradingSessionDAO(connection_handler.session)
        self.decision_dao = TradingDecisionDAO(connection_handler.session)

    async def create_session(
        self,
        symbol: str,
        risk_profile: str = "neutral",
        model_provider: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> Tuple[UUID, str]:
        """
        Create a new trading session record.

        Args:
            symbol: Stock symbol
            risk_profile: Risk profile to use
            model_provider: Optional LLM provider override
            model_name: Optional model name override

        Returns:
            Tuple of (session_id, request_id)
        """
        request_id = str(uuid.uuid4())

        session = await self.session_dao.create_session(
            symbol=symbol,
            request_id=request_id,
            risk_profile=risk_profile,
            model_provider=model_provider or loaded_config.default_llm_provider,
            model_name=model_name,
        )

        await self.connection_handler.session_commit()

        logger.info(
            "session_created",
            session_id=str(session.id),
            symbol=symbol,
            request_id=request_id,
        )

        return session.id, request_id

    async def get_session(self, session_id: UUID) -> Optional[Dict[str, Any]]:
        """Get session by ID."""
        session = await self.session_dao.get_by_pk(session_id)
        if not session:
            return None

        return self._format_session(session)

    async def get_session_detail(self, session_id: UUID) -> Optional[Dict[str, Any]]:
        """Get detailed session data including all stage outputs."""
        session = await self.session_dao.get_by_pk(session_id)
        if not session:
            return None

        return self._format_session_detail(session)

    async def list_sessions(
        self,
        symbol: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        List trading sessions with optional filtering.

        Args:
            symbol: Filter by symbol
            limit: Max results
            offset: Pagination offset

        Returns:
            Tuple of (sessions, total_count)
        """
        if symbol:
            sessions = await self.session_dao.get_by_symbol(symbol, limit=limit)
        else:
            sessions = await self.session_dao.get_recent_sessions(limit=limit)

        # For simplicity, we're not implementing true pagination with offset
        # In production, add proper offset support to DAO
        formatted = [self._format_session(s) for s in sessions]

        return formatted, len(formatted)

    async def update_session_status(
        self,
        session_id: UUID,
        status: str,
        error_message: Optional[str] = None,
    ) -> bool:
        """Update session status."""
        session = await self.session_dao.update_status(
            session_id=session_id,
            status=status,
            error_message=error_message,
        )
        await self.connection_handler.session_commit()
        return session is not None

    async def save_analyst_outputs(
        self,
        session_id: UUID,
        outputs: Dict[str, Any],
    ) -> bool:
        """Save analyst team outputs."""
        session = await self.session_dao.update_analyst_outputs(
            session_id=session_id,
            outputs=outputs,
        )
        await self.connection_handler.session_commit()
        return session is not None

    async def save_researcher_output(
        self,
        session_id: UUID,
        output: Dict[str, Any],
    ) -> bool:
        """Save researcher team output."""
        session = await self.session_dao.update_researcher_output(
            session_id=session_id,
            output=output,
        )
        await self.connection_handler.session_commit()
        return session is not None

    async def save_risk_assessment(
        self,
        session_id: UUID,
        assessment: Dict[str, Any],
    ) -> bool:
        """Save risk assessment."""
        session = await self.session_dao.update_risk_assessment(
            session_id=session_id,
            assessment=assessment,
        )
        await self.connection_handler.session_commit()
        return session is not None

    async def save_proposal(
        self,
        session_id: UUID,
        proposal: Dict[str, Any],
    ) -> bool:
        """Save trading proposal."""
        session = await self.session_dao.update_proposal(
            session_id=session_id,
            proposal=proposal,
        )
        await self.connection_handler.session_commit()
        return session is not None

    async def save_authorization(
        self,
        session_id: UUID,
        authorization: Dict[str, Any],
    ) -> bool:
        """Save authorization decision."""
        session = await self.session_dao.update_authorization(
            session_id=session_id,
            authorization=authorization,
        )
        await self.connection_handler.session_commit()
        return session is not None

    async def complete_session(
        self,
        session_id: UUID,
        execution_result: Dict[str, Any],
        final_signal: str,
        final_confidence: float,
        latency_ms: float,
    ) -> bool:
        """Complete a session with final results."""
        session = await self.session_dao.complete_session(
            session_id=session_id,
            execution_result=execution_result,
            final_signal=final_signal,
            final_confidence=final_confidence,
            latency_ms=latency_ms,
        )
        await self.connection_handler.session_commit()
        return session is not None

    async def create_decision(
        self,
        session_id: UUID,
        symbol: str,
        action: str,
        shares: Optional[int] = None,
        entry_price: Optional[float] = None,
        stop_loss: Optional[float] = None,
        target_price: Optional[float] = None,
        authorized: bool = False,
        executed: bool = False,
        execution_price: Optional[float] = None,
        conviction: Optional[str] = None,
        risk_reward_ratio: Optional[float] = None,
        rationale: Optional[str] = None,
    ) -> UUID:
        """Create a trading decision record."""
        decision = await self.decision_dao.create_decision(
            session_id=session_id,
            symbol=symbol,
            action=action,
            shares=shares,
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_price=target_price,
            authorized=authorized,
            executed=executed,
            execution_price=execution_price,
            conviction=conviction,
            risk_reward_ratio=risk_reward_ratio,
            rationale=rationale,
        )
        await self.connection_handler.session_commit()
        return decision.id

    async def get_decision_by_session(
        self,
        session_id: UUID,
    ) -> Optional[Dict[str, Any]]:
        """Get decision for a session."""
        decision = await self.decision_dao.get_by_session(session_id)
        if not decision:
            return None

        return {
            "id": str(decision.id),
            "session_id": str(decision.session_id),
            "symbol": decision.symbol,
            "action": decision.action,
            "shares": decision.shares,
            "entry_price": decision.entry_price,
            "stop_loss": decision.stop_loss,
            "target_price": decision.target_price,
            "authorized": decision.authorized,
            "executed": decision.executed,
            "execution_price": decision.execution_price,
            "conviction": decision.conviction,
            "risk_reward_ratio": decision.risk_reward_ratio,
            "rationale": decision.rationale,
            "created_at": decision.created_at,
        }

    def _format_session(self, session) -> Dict[str, Any]:
        """Format session for API response."""
        return {
            "id": str(session.id),
            "symbol": session.symbol,
            "status": session.status,
            "risk_profile": session.risk_profile,
            "final_signal": session.final_signal,
            "final_confidence": session.final_confidence,
            "latency_ms": session.latency_ms,
            "error_message": session.error_message,
            "created_at": session.created_at,
        }

    def _format_session_detail(self, session) -> Dict[str, Any]:
        """Format detailed session for API response."""
        return {
            "id": str(session.id),
            "symbol": session.symbol,
            "status": session.status,
            "risk_profile": session.risk_profile,
            "model_provider": session.model_provider,
            "model_name": session.model_name,
            "analyst_outputs": session.analyst_outputs,
            "researcher_output": session.researcher_output,
            "risk_assessment": session.risk_assessment,
            "trading_proposal": session.trading_proposal,
            "authorization": session.authorization,
            "execution_result": session.execution_result,
            "final_signal": session.final_signal,
            "final_confidence": session.final_confidence,
            "latency_ms": session.latency_ms,
            "error_message": session.error_message,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
        }


class TradingOrchestrationService:
    """
    Service for running trading orchestration workflows.

    This service handles the orchestration without holding DB sessions
    during long-running LLM operations.
    """

    def __init__(self):
        """Initialize orchestration service."""
        self._orchestrator: Optional[MasterOrchestrator] = None

    def _get_orchestrator(
        self,
        model_provider: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> MasterOrchestrator:
        """Get or create orchestrator instance."""
        if self._orchestrator is None:
            self._orchestrator = MasterOrchestrator(
                model_provider=model_provider or loaded_config.default_llm_provider,
                model_name=model_name,
            )
        return self._orchestrator

    async def run_analysis(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Run analysis only (no trading).

        Args:
            symbol: Stock symbol to analyze

        Returns:
            Analysis result
        """
        request_id = str(uuid.uuid4())
        orchestrator = self._get_orchestrator()

        logger.info(
            "analysis_started",
            symbol=symbol,
            request_id=request_id,
        )

        result = await orchestrator.analyze_only(
            symbol=symbol,
            request_id=request_id,
        )

        logger.info(
            "analysis_completed",
            symbol=symbol,
            request_id=request_id,
            recommendation=result.get("recommendation"),
        )

        return result

    async def run_trading_session(
        self,
        symbol: str,
        risk_profile: str = "neutral",
        execute_trades: bool = True,
        model_provider: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Run a complete trading session.

        This method:
        1. Creates a session record
        2. Runs the orchestrator workflow
        3. Updates the session with results
        4. Creates a decision record

        Args:
            symbol: Stock symbol
            risk_profile: Risk profile to use
            execute_trades: Whether to execute trades
            model_provider: Optional LLM provider override
            model_name: Optional model name override

        Returns:
            Complete session result
        """
        # Step 1: Create session record
        async with get_connection_handler_for_app() as connection_handler:
            service = TradingService(connection_handler)
            session_id, request_id = await service.create_session(
                symbol=symbol,
                risk_profile=risk_profile,
                model_provider=model_provider,
                model_name=model_name,
            )

        logger.info(
            "trading_session_started",
            session_id=str(session_id),
            symbol=symbol,
            risk_profile=risk_profile,
        )

        try:
            # Step 2: Run orchestrator workflow (no DB session held)
            orchestrator = self._get_orchestrator(
                model_provider=model_provider,
                model_name=model_name,
            )

            result = await orchestrator.run_workflow(
                symbol=symbol,
                session_id=session_id,
                request_id=request_id,
                risk_profile=risk_profile,
                execute_trades=execute_trades,
            )

            # Step 3: Update session with results
            async with get_connection_handler_for_app() as connection_handler:
                service = TradingService(connection_handler)

                if result.success:
                    await service.complete_session(
                        session_id=session_id,
                        execution_result=result.execution,
                        final_signal=result.signal,
                        final_confidence=result.confidence,
                        latency_ms=result.latency_ms,
                    )

                    # Create decision record
                    decision = result.decision
                    await service.create_decision(
                        session_id=session_id,
                        symbol=symbol,
                        action=decision.get("action", "HOLD"),
                        shares=decision.get("shares"),
                        entry_price=decision.get("entry_price"),
                        stop_loss=decision.get("stop_loss"),
                        target_price=decision.get("target_price"),
                        authorized=decision.get("authorized", False),
                        executed=result.execution.get("executed", False),
                        execution_price=result.execution.get("order", {}).get("filled_price"),
                        conviction=decision.get("conviction"),
                        risk_reward_ratio=decision.get("risk_reward_ratio"),
                        rationale=decision.get("authorization_status"),
                    )
                else:
                    await service.update_session_status(
                        session_id=session_id,
                        status="failed",
                        error_message=result.error,
                    )

            logger.info(
                "trading_session_completed",
                session_id=str(session_id),
                symbol=symbol,
                success=result.success,
                signal=result.signal,
            )

            return {
                "session_id": str(session_id),
                "symbol": symbol,
                "success": result.success,
                "signal": result.signal,
                "confidence": result.confidence,
                "decision": result.decision,
                "execution": result.execution,
                "latency_ms": result.latency_ms,
                "error": result.error,
            }

        except Exception as e:
            logger.error(
                "trading_session_failed",
                session_id=str(session_id),
                symbol=symbol,
                error=str(e),
                exc_info=True,
            )

            # Update session as failed
            async with get_connection_handler_for_app() as connection_handler:
                service = TradingService(connection_handler)
                await service.update_session_status(
                    session_id=session_id,
                    status="failed",
                    error_message=str(e),
                )

            return {
                "session_id": str(session_id),
                "symbol": symbol,
                "success": False,
                "signal": "HOLD",
                "confidence": 0.0,
                "decision": {"action": "HOLD", "reason": "error"},
                "execution": {"executed": False, "reason": "error"},
                "latency_ms": 0.0,
                "error": str(e),
            }

    async def get_portfolio_status(self) -> Dict[str, Any]:
        """Get current portfolio status from the broker."""
        orchestrator = self._get_orchestrator()
        return await orchestrator.get_portfolio_status()
