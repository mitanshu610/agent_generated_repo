# =============================================================================
# agents/researcher_team/orchestrator.py
# =============================================================================
"""
Researcher Team Orchestrator.

Coordinates bullish and bearish researchers and the discussion mechanism
to produce a consensus recommendation.
"""
import asyncio
from typing import Any, Dict, List, Optional

from agents.base import AgentOutput, AgentSignal
from agents.researcher_team.bullish_researcher import BullishResearcher
from agents.researcher_team.bearish_researcher import BearishResearcher
from agents.researcher_team.discussion import ResearchDiscussion
from config.logging import get_logger


logger = get_logger(__name__)


class ResearcherTeamOrchestrator:
    """
    Orchestrates the researcher team debate and consensus process.

    Flow:
    1. Bull and Bear researchers build their cases in parallel
    2. Discussion mechanism facilitates debate
    3. Consensus recommendation is produced
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        """
        Initialize the orchestrator.

        Args:
            model_provider: LLM provider
            model_name: Model name
        """
        self.model_provider = model_provider
        self.model_name = model_name

        self.bullish_researcher = BullishResearcher(model_provider, model_name)
        self.bearish_researcher = BearishResearcher(model_provider, model_name)
        self.discussion = ResearchDiscussion(model_provider, model_name)

    async def run_research(
        self,
        symbol: str,
        analyst_outputs: List[AgentOutput],
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Run the full research process.

        Args:
            symbol: Stock symbol
            analyst_outputs: Outputs from analyst team
            request_id: Request ID for tracking

        Returns:
            Research results with consensus recommendation
        """
        logger.info(
            "researcher_team_starting",
            symbol=symbol,
            request_id=request_id,
            analyst_count=len(analyst_outputs),
        )

        # Run bull and bear research in parallel
        bull_task = self.bullish_researcher.research(symbol, analyst_outputs)
        bear_task = self.bearish_researcher.research(symbol, analyst_outputs)

        bull_case, bear_case = await asyncio.gather(bull_task, bear_task)

        logger.info(
            "research_cases_complete",
            symbol=symbol,
            bull_signal=bull_case.signal.value if bull_case.signal else "none",
            bear_signal=bear_case.signal.value if bear_case.signal else "none",
        )

        # Run discussion to reach consensus
        discussion_result = await self.discussion.run_discussion(
            symbol=symbol,
            bull_case=bull_case,
            bear_case=bear_case,
        )

        logger.info(
            "researcher_team_completed",
            symbol=symbol,
            consensus=discussion_result.get("consensus_signal"),
            request_id=request_id,
        )

        return {
            "symbol": symbol,
            "bull_case": bull_case.to_dict(),
            "bear_case": bear_case.to_dict(),
            "discussion": discussion_result,
            "consensus_signal": discussion_result.get("consensus_signal"),
            "consensus_confidence": discussion_result.get("consensus_confidence"),
            "request_id": request_id,
        }

    async def quick_consensus(
        self,
        symbol: str,
        analyst_outputs: List[AgentOutput],
    ) -> AgentOutput:
        """
        Get a quick consensus without full discussion (for speed).

        Args:
            symbol: Stock symbol
            analyst_outputs: Analyst outputs

        Returns:
            Single AgentOutput with consensus
        """
        # Run researchers in parallel
        bull_task = self.bullish_researcher.research(symbol, analyst_outputs)
        bear_task = self.bearish_researcher.research(symbol, analyst_outputs)

        bull_case, bear_case = await asyncio.gather(bull_task, bear_task)

        # Simple consensus based on confidence-weighted signals
        bull_score = 1 if bull_case.signal in (AgentSignal.BUY, AgentSignal.STRONG_BUY) else 0
        bear_score = 1 if bear_case.signal in (AgentSignal.SELL, AgentSignal.STRONG_SELL) else 0

        if bull_case.confidence > bear_case.confidence + 0.2:
            consensus_signal = bull_case.signal
            consensus_analysis = f"Bull case prevails.\n\nBull: {bull_case.analysis[:500]}"
        elif bear_case.confidence > bull_case.confidence + 0.2:
            consensus_signal = bear_case.signal
            consensus_analysis = f"Bear case prevails.\n\nBear: {bear_case.analysis[:500]}"
        else:
            consensus_signal = AgentSignal.HOLD
            consensus_analysis = f"Mixed signals - HOLD recommended.\n\nBull: {bull_case.analysis[:300]}\n\nBear: {bear_case.analysis[:300]}"

        avg_confidence = (bull_case.confidence + bear_case.confidence) / 2

        return AgentOutput(
            agent_name="researcher.consensus",
            role=bull_case.role,
            signal=consensus_signal,
            confidence=avg_confidence,
            analysis=consensus_analysis,
            reasoning="Quick consensus from bull/bear researchers.",
            data={
                "symbol": symbol,
                "bull_signal": bull_case.signal.value if bull_case.signal else None,
                "bear_signal": bear_case.signal.value if bear_case.signal else None,
            },
        )


# =============================================================================
# Convenience Functions
# =============================================================================

async def run_researcher_team(
    symbol: str,
    analyst_outputs: List[AgentOutput],
    request_id: Optional[str] = None,
    model_provider: str = "openai",
    model_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Convenience function to run the researcher team.

    Args:
        symbol: Stock symbol
        analyst_outputs: Outputs from analyst team
        request_id: Request ID
        model_provider: LLM provider
        model_name: Model name

    Returns:
        Research results
    """
    orchestrator = ResearcherTeamOrchestrator(model_provider, model_name)
    return await orchestrator.run_research(symbol, analyst_outputs, request_id)
