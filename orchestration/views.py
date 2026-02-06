# =============================================================================
# orchestration/views.py
# =============================================================================
"""
Views/handlers for trading orchestration API endpoints.
"""
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, Query

from config.logging import get_logger
from orchestration.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    AnalysisResultData,
    CreateSessionRequest,
    SessionResponse,
    SessionDetailResponse,
    SessionListResponse,
    SessionData,
    SessionDetailData,
    SessionListData,
    PortfolioResponse,
    PortfolioData,
    RiskProfileEnum,
)
from orchestration.services import TradingService, TradingOrchestrationService
from utils.connection_handler import get_connection_handler_for_app


logger = get_logger(__name__)


# =============================================================================
# Analysis Endpoints
# =============================================================================

async def analyze_symbol(request: AnalyzeRequest):
    """
    Analyze a stock symbol without trading.

    Runs the analyst and researcher teams to generate
    a recommendation without executing any trades.
    """
    try:
        service = TradingOrchestrationService()
        result = await service.run_analysis(symbol=request.symbol)

        return AnalyzeResponse(
            success=True,
            data=AnalysisResultData(
                symbol=result["symbol"],
                analyst_summary=result["analyst_summary"],
                analyst_signal=result["analyst_signal"],
                analyst_confidence=result["analyst_confidence"],
                researcher_consensus=result["researcher_consensus"],
                researcher_signal=result["researcher_signal"],
                researcher_confidence=result["researcher_confidence"],
                recommendation=result["recommendation"],
            ),
            message=f"Analysis completed for {request.symbol}",
        )

    except Exception as e:
        logger.error(
            "analyze_symbol_failed",
            symbol=request.symbol,
            error=str(e),
            exc_info=True,
        )
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Session Endpoints
# =============================================================================

async def create_session(request: CreateSessionRequest):
    """
    Create and run a new trading session.

    This endpoint:
    1. Creates a session record
    2. Runs the complete trading workflow
    3. Returns the final result
    """
    try:
        service = TradingOrchestrationService()
        result = await service.run_trading_session(
            symbol=request.symbol,
            risk_profile=request.risk_profile.value,
            execute_trades=request.execute_trades,
            model_provider=request.model_provider,
            model_name=request.model_name,
        )

        return SessionResponse(
            success=result["success"],
            data=result,
            message=f"Trading session {'completed' if result['success'] else 'failed'} for {request.symbol}",
        )

    except Exception as e:
        logger.error(
            "create_session_failed",
            symbol=request.symbol,
            error=str(e),
            exc_info=True,
        )
        raise HTTPException(status_code=500, detail=str(e))


async def get_session(session_id: UUID):
    """
    Get detailed session data by ID.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            service = TradingService(connection_handler)
            session = await service.get_session_detail(session_id)

            if not session:
                raise HTTPException(status_code=404, detail="Session not found")

            return SessionDetailResponse(
                success=True,
                data=SessionDetailData(**session),
                message="Session retrieved successfully",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "get_session_failed",
            session_id=str(session_id),
            error=str(e),
        )
        raise HTTPException(status_code=500, detail=str(e))


async def list_sessions(
    symbol: Optional[str] = Query(default=None, description="Filter by symbol"),
    limit: int = Query(default=20, ge=1, le=100, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
):
    """
    List trading sessions with optional filtering.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            service = TradingService(connection_handler)
            sessions, total = await service.list_sessions(
                symbol=symbol,
                limit=limit,
                offset=offset,
            )

            session_data = [SessionData(**s) for s in sessions]

            return SessionListResponse(
                success=True,
                data=SessionListData(
                    sessions=session_data,
                    total=total,
                    limit=limit,
                    offset=offset,
                ),
                message=f"Found {total} sessions",
            )

    except Exception as e:
        logger.error(
            "list_sessions_failed",
            symbol=symbol,
            error=str(e),
        )
        raise HTTPException(status_code=500, detail=str(e))


async def get_session_decision(session_id: UUID):
    """
    Get the trading decision for a session.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            service = TradingService(connection_handler)
            decision = await service.get_decision_by_session(session_id)

            if not decision:
                raise HTTPException(
                    status_code=404,
                    detail="Decision not found for session"
                )

            return {
                "success": True,
                "data": decision,
                "message": "Decision retrieved successfully",
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "get_session_decision_failed",
            session_id=str(session_id),
            error=str(e),
        )
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Portfolio Endpoints
# =============================================================================

async def get_portfolio():
    """
    Get current portfolio status.

    Returns the paper trading portfolio including
    cash, positions, and total value.
    """
    try:
        service = TradingOrchestrationService()
        portfolio = await service.get_portfolio_status()

        return PortfolioResponse(
            success=True,
            data=PortfolioData(
                cash=portfolio["cash"],
                positions_value=portfolio["positions_value"],
                total_value=portfolio["total_value"],
                total_return=portfolio["total_return"],
                positions=portfolio.get("positions", {}),
            ),
            message="Portfolio retrieved successfully",
        )

    except Exception as e:
        logger.error(
            "get_portfolio_failed",
            error=str(e),
        )
        raise HTTPException(status_code=500, detail=str(e))


# =============================================================================
# Symbol Endpoints
# =============================================================================

async def get_sessions_by_symbol(
    symbol: str,
    limit: int = Query(default=10, ge=1, le=50, description="Max results"),
):
    """
    Get recent sessions for a specific symbol.
    """
    try:
        async with get_connection_handler_for_app() as connection_handler:
            service = TradingService(connection_handler)
            sessions, total = await service.list_sessions(
                symbol=symbol.upper(),
                limit=limit,
                offset=0,
            )

            session_data = [SessionData(**s) for s in sessions]

            return SessionListResponse(
                success=True,
                data=SessionListData(
                    sessions=session_data,
                    total=total,
                    limit=limit,
                    offset=0,
                ),
                message=f"Found {total} sessions for {symbol.upper()}",
            )

    except Exception as e:
        logger.error(
            "get_sessions_by_symbol_failed",
            symbol=symbol,
            error=str(e),
        )
        raise HTTPException(status_code=500, detail=str(e))
