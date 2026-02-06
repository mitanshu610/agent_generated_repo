# =============================================================================
# orchestration/temporal/workers.py
# =============================================================================
"""
Temporal workers for trading orchestration.

This file MUST be imported in entrypoint.py to register workers.
"""
from temporalio.worker import Worker

from config.logging import get_logger
from utils.temporal.client import TemporalClient
from utils.temporal.worker_registry import register_worker

from orchestration.temporal.constants import TRADING_TASK_QUEUE
from orchestration.temporal.workflows import (
    TradingWorkflow,
    AnalysisWorkflow,
)
from orchestration.temporal.activities import (
    run_analyst_team,
    run_researcher_team,
    run_risk_assessment,
    create_trading_proposal,
    authorize_trade,
    execute_trade,
    get_portfolio_status,
)


logger = get_logger(__name__)


# =============================================================================
# Trading Worker
# =============================================================================

@register_worker("trading_worker")
async def run_trading_worker():
    """
    Run the Temporal worker for trading orchestration.

    This worker handles:
    - TradingWorkflow: Complete trading pipeline
    - AnalysisWorkflow: Analysis-only pipeline

    Activities:
    - run_analyst_team: Run all analysts in parallel
    - run_researcher_team: Bull/bear debate and consensus
    - run_risk_assessment: Risk evaluation
    - create_trading_proposal: Generate trade proposal
    - authorize_trade: Manager authorization
    - execute_trade: Paper trade execution
    - get_portfolio_status: Portfolio queries
    """
    logger.info(
        "trading_worker_starting",
        task_queue=TRADING_TASK_QUEUE,
    )

    client = TemporalClient()
    temporal_client = await client.get_client()

    worker = Worker(
        temporal_client,
        task_queue=TRADING_TASK_QUEUE,
        workflows=[
            TradingWorkflow,
            AnalysisWorkflow,
        ],
        activities=[
            run_analyst_team,
            run_researcher_team,
            run_risk_assessment,
            create_trading_proposal,
            authorize_trade,
            execute_trade,
            get_portfolio_status,
        ],
    )

    logger.info(
        "trading_worker_running",
        task_queue=TRADING_TASK_QUEUE,
        workflows=["TradingWorkflow", "AnalysisWorkflow"],
        activities=[
            "run_analyst_team",
            "run_researcher_team",
            "run_risk_assessment",
            "create_trading_proposal",
            "authorize_trade",
            "execute_trade",
            "get_portfolio_status",
        ],
    )

    await worker.run()
