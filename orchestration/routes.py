# =============================================================================
# orchestration/routes.py
# =============================================================================
"""
Routes for trading orchestration API.
"""
from fastapi import APIRouter

from orchestration.schemas import (
    AnalyzeResponse,
    SessionResponse,
    SessionDetailResponse,
    SessionListResponse,
    PortfolioResponse,
)
from orchestration.views import (
    analyze_symbol,
    create_session,
    get_session,
    list_sessions,
    get_session_decision,
    get_portfolio,
    get_sessions_by_symbol,
)


# Create router with trading prefix
router = APIRouter(prefix="/trading")


# =============================================================================
# Analysis Endpoints
# =============================================================================

router.add_api_route(
    path="/analyze",
    endpoint=analyze_symbol,
    methods=["POST"],
    response_model=AnalyzeResponse,
    description="Analyze a stock symbol without executing trades",
    tags=["Trading Analysis"],
)


# =============================================================================
# Session Endpoints
# =============================================================================

router.add_api_route(
    path="/sessions",
    endpoint=create_session,
    methods=["POST"],
    response_model=SessionResponse,
    description="Create and run a new trading session",
    tags=["Trading Sessions"],
)

router.add_api_route(
    path="/sessions",
    endpoint=list_sessions,
    methods=["GET"],
    response_model=SessionListResponse,
    description="List trading sessions with optional filtering",
    tags=["Trading Sessions"],
)

router.add_api_route(
    path="/sessions/{session_id}",
    endpoint=get_session,
    methods=["GET"],
    response_model=SessionDetailResponse,
    description="Get detailed session data by ID",
    tags=["Trading Sessions"],
)

router.add_api_route(
    path="/sessions/{session_id}/decision",
    endpoint=get_session_decision,
    methods=["GET"],
    description="Get the trading decision for a session",
    tags=["Trading Sessions"],
)


# =============================================================================
# Portfolio Endpoints
# =============================================================================

router.add_api_route(
    path="/portfolio",
    endpoint=get_portfolio,
    methods=["GET"],
    response_model=PortfolioResponse,
    description="Get current paper trading portfolio status",
    tags=["Portfolio"],
)


# =============================================================================
# Symbol Endpoints
# =============================================================================

router.add_api_route(
    path="/symbols/{symbol}/sessions",
    endpoint=get_sessions_by_symbol,
    methods=["GET"],
    response_model=SessionListResponse,
    description="Get recent sessions for a specific symbol",
    tags=["Trading Sessions"],
)
