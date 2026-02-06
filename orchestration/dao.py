# =============================================================================
# orchestration/dao.py
# =============================================================================
"""
DAO for trading orchestration.
"""
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from utils.dao import BaseDAO
from orchestration.models import TradingSession, TradingDecision


class TradingSessionDAO(BaseDAO):
    """DAO for TradingSession model."""

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, db_model=TradingSession)

    async def create_session(
        self,
        symbol: str,
        request_id: Optional[str] = None,
        risk_profile: str = "neutral",
        model_provider: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> TradingSession:
        """Create a new trading session."""
        return self.add_object(
            symbol=symbol.upper(),
            request_id=request_id,
            risk_profile=risk_profile,
            model_provider=model_provider,
            model_name=model_name,
            status="pending",
        )

    async def update_status(
        self,
        session_id: UUID,
        status: str,
        error_message: Optional[str] = None,
    ) -> Optional[TradingSession]:
        """Update session status."""
        query = select(TradingSession).where(TradingSession.id == session_id)
        result = await self._execute_query(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        session.status = status
        if error_message:
            session.error_message = error_message

        await self._flush()
        return session

    async def update_analyst_outputs(
        self,
        session_id: UUID,
        outputs: Dict[str, Any],
    ) -> Optional[TradingSession]:
        """Update analyst outputs."""
        query = select(TradingSession).where(TradingSession.id == session_id)
        result = await self._execute_query(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        session.analyst_outputs = outputs
        session.status = "analyzing"
        self.flag_modified(session, "analyst_outputs")
        await self._flush()
        return session

    async def update_researcher_output(
        self,
        session_id: UUID,
        output: Dict[str, Any],
    ) -> Optional[TradingSession]:
        """Update researcher output."""
        query = select(TradingSession).where(TradingSession.id == session_id)
        result = await self._execute_query(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        session.researcher_output = output
        session.status = "researching"
        self.flag_modified(session, "researcher_output")
        await self._flush()
        return session

    async def update_risk_assessment(
        self,
        session_id: UUID,
        assessment: Dict[str, Any],
    ) -> Optional[TradingSession]:
        """Update risk assessment."""
        query = select(TradingSession).where(TradingSession.id == session_id)
        result = await self._execute_query(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        session.risk_assessment = assessment
        session.status = "risk_assessment"
        self.flag_modified(session, "risk_assessment")
        await self._flush()
        return session

    async def update_proposal(
        self,
        session_id: UUID,
        proposal: Dict[str, Any],
    ) -> Optional[TradingSession]:
        """Update trading proposal."""
        query = select(TradingSession).where(TradingSession.id == session_id)
        result = await self._execute_query(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        session.trading_proposal = proposal
        session.status = "proposing"
        self.flag_modified(session, "trading_proposal")
        await self._flush()
        return session

    async def update_authorization(
        self,
        session_id: UUID,
        authorization: Dict[str, Any],
    ) -> Optional[TradingSession]:
        """Update authorization."""
        query = select(TradingSession).where(TradingSession.id == session_id)
        result = await self._execute_query(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        session.authorization = authorization
        session.status = "authorizing"
        self.flag_modified(session, "authorization")
        await self._flush()
        return session

    async def complete_session(
        self,
        session_id: UUID,
        execution_result: Dict[str, Any],
        final_signal: str,
        final_confidence: float,
        latency_ms: float,
    ) -> Optional[TradingSession]:
        """Complete a session with final results."""
        query = select(TradingSession).where(TradingSession.id == session_id)
        result = await self._execute_query(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        session.execution_result = execution_result
        session.final_signal = final_signal
        session.final_confidence = final_confidence
        session.latency_ms = latency_ms
        session.status = "completed"
        self.flag_modified(session, "execution_result")
        await self._flush()
        return session

    async def get_by_symbol(
        self,
        symbol: str,
        limit: int = 10,
    ) -> List[TradingSession]:
        """Get sessions for a symbol."""
        query = (
            select(TradingSession)
            .where(TradingSession.symbol == symbol.upper())
            .order_by(desc(TradingSession.created_at))
            .limit(limit)
        )
        result = await self._execute_query(query)
        return list(result.scalars().all())

    async def get_recent_sessions(
        self,
        limit: int = 20,
    ) -> List[TradingSession]:
        """Get recent sessions."""
        query = (
            select(TradingSession)
            .order_by(desc(TradingSession.created_at))
            .limit(limit)
        )
        result = await self._execute_query(query)
        return list(result.scalars().all())


class TradingDecisionDAO(BaseDAO):
    """DAO for TradingDecision model."""

    def __init__(self, session: AsyncSession):
        super().__init__(session=session, db_model=TradingDecision)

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
    ) -> TradingDecision:
        """Create a trading decision."""
        return self.add_object(
            session_id=session_id,
            symbol=symbol.upper(),
            action=action.upper(),
            shares=shares,
            entry_price=entry_price,
            stop_loss=stop_loss,
            target_price=target_price,
            authorized=authorized,
            executed=executed,
            execution_price=execution_price,
            conviction=conviction,
            risk_reward_ratio=risk_reward_ratio,
            rationale=rationale[:1000] if rationale else None,
        )

    async def get_by_session(
        self,
        session_id: UUID,
    ) -> Optional[TradingDecision]:
        """Get decision for a session."""
        query = select(TradingDecision).where(TradingDecision.session_id == session_id)
        result = await self._execute_query(query)
        return result.scalar_one_or_none()
