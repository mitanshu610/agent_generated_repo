# =============================================================================
# agents/analyst_team/orchestrator.py
# =============================================================================
"""
Analyst Team Orchestrator.

Coordinates all four analysts (fundamentals, sentiment, news, technical)
to run in parallel and aggregates their results.
"""
import asyncio
from typing import Any, Dict, List, Optional

from agents.base import AgentOutput, AgentSignal, AgentRole
from agents.analyst_team.fundamentals_analyst import FundamentalsAnalyst
from agents.analyst_team.sentiment_analyst import SentimentAnalyst
from agents.analyst_team.news_analyst import NewsAnalyst
from agents.analyst_team.technical_analyst import TechnicalAnalyst
from config.logging import get_logger


logger = get_logger(__name__)


class AnalystTeamOrchestrator:
    """
    Orchestrates the analyst team to run analyses in parallel.

    Coordinates:
    - Fundamentals Analyst
    - Sentiment Analyst
    - News Analyst
    - Technical Analyst
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        """
        Initialize the orchestrator with all analysts.

        Args:
            model_provider: LLM provider for all agents
            model_name: Model name (uses default if None)
        """
        self.model_provider = model_provider
        self.model_name = model_name

        # Initialize all analysts
        self.fundamentals_analyst = FundamentalsAnalyst(model_provider, model_name)
        self.sentiment_analyst = SentimentAnalyst(model_provider, model_name)
        self.news_analyst = NewsAnalyst(model_provider, model_name)
        self.technical_analyst = TechnicalAnalyst(model_provider, model_name)

        self.analysts = [
            self.fundamentals_analyst,
            self.sentiment_analyst,
            self.news_analyst,
            self.technical_analyst,
        ]

    async def run_all_analysts(
        self,
        symbol: str,
        request_id: Optional[str] = None,
        include: Optional[List[str]] = None,
    ) -> Dict[str, AgentOutput]:
        """
        Run all analysts in parallel.

        Args:
            symbol: Stock symbol to analyze
            request_id: Request ID for tracking
            include: Optional list of analyst names to include (runs all if None)

        Returns:
            Dictionary mapping analyst names to their outputs
        """
        logger.info(
            "analyst_team_starting",
            symbol=symbol,
            request_id=request_id,
        )

        # Prepare input data
        input_data = {
            "symbol": symbol,
            "request_id": request_id,
        }

        # Filter analysts if include list provided
        analysts_to_run = self.analysts
        if include:
            analysts_to_run = [a for a in self.analysts if a.name in include]

        # Create tasks for parallel execution
        async def run_analyst(analyst):
            try:
                result = await analyst.run(input_data)
                return analyst.name, result
            except Exception as e:
                logger.error(
                    "analyst_failed",
                    analyst=analyst.name,
                    symbol=symbol,
                    error=str(e),
                )
                return analyst.name, AgentOutput(
                    agent_name=analyst.full_name,
                    role=analyst.role,
                    signal=AgentSignal.HOLD,
                    confidence=0.0,
                    analysis=f"Analysis failed: {str(e)}",
                    reasoning="Error during analysis",
                )

        # Run all analysts in parallel
        tasks = [run_analyst(analyst) for analyst in analysts_to_run]
        results = await asyncio.gather(*tasks)

        # Collect results
        outputs = {}
        for name, output in results:
            outputs[name] = output

        logger.info(
            "analyst_team_completed",
            symbol=symbol,
            analysts_run=list(outputs.keys()),
            request_id=request_id,
        )

        return outputs

    def aggregate_signals(
        self,
        outputs: Dict[str, AgentOutput],
        weights: Optional[Dict[str, float]] = None,
    ) -> Dict[str, Any]:
        """
        Aggregate signals from all analysts into a consensus view.

        Args:
            outputs: Dictionary of analyst outputs
            weights: Optional weights for each analyst (default equal weight)

        Returns:
            Aggregated analysis with consensus signal
        """
        if not outputs:
            return {
                "consensus_signal": AgentSignal.HOLD,
                "consensus_confidence": 0.0,
                "breakdown": {},
            }

        # Default equal weights
        if weights is None:
            weights = {name: 1.0 for name in outputs}

        # Normalize weights
        total_weight = sum(weights.get(name, 1.0) for name in outputs)
        normalized_weights = {
            name: weights.get(name, 1.0) / total_weight
            for name in outputs
        }

        # Signal scoring
        signal_scores = {
            AgentSignal.STRONG_BUY: 2,
            AgentSignal.BUY: 1,
            AgentSignal.HOLD: 0,
            AgentSignal.SELL: -1,
            AgentSignal.STRONG_SELL: -2,
        }

        # Calculate weighted score
        weighted_score = 0
        weighted_confidence = 0
        breakdown = {}

        for name, output in outputs.items():
            weight = normalized_weights.get(name, 0)

            if output.signal:
                score = signal_scores.get(output.signal, 0)
                weighted_score += score * weight * output.confidence
                weighted_confidence += output.confidence * weight

            breakdown[name] = {
                "signal": output.signal.value if output.signal else "none",
                "confidence": output.confidence,
                "weight": weight,
            }

        # Map score back to signal
        consensus_signal = AgentSignal.HOLD
        if weighted_score >= 1.0:
            consensus_signal = AgentSignal.STRONG_BUY
        elif weighted_score >= 0.3:
            consensus_signal = AgentSignal.BUY
        elif weighted_score <= -1.0:
            consensus_signal = AgentSignal.STRONG_SELL
        elif weighted_score <= -0.3:
            consensus_signal = AgentSignal.SELL

        # Count agreement
        signals = [o.signal for o in outputs.values() if o.signal]
        bullish_count = sum(1 for s in signals if s in (AgentSignal.STRONG_BUY, AgentSignal.BUY))
        bearish_count = sum(1 for s in signals if s in (AgentSignal.STRONG_SELL, AgentSignal.SELL))
        neutral_count = sum(1 for s in signals if s == AgentSignal.HOLD)

        return {
            "consensus_signal": consensus_signal,
            "consensus_confidence": weighted_confidence,
            "weighted_score": weighted_score,
            "breakdown": breakdown,
            "agreement": {
                "bullish": bullish_count,
                "bearish": bearish_count,
                "neutral": neutral_count,
                "total": len(signals),
            },
        }

    async def analyze(
        self,
        symbol: str,
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Run complete analyst team analysis.

        Args:
            symbol: Stock symbol
            request_id: Request ID for tracking

        Returns:
            Complete analysis with individual outputs and consensus
        """
        # Run all analysts
        outputs = await self.run_all_analysts(symbol, request_id)

        # Aggregate into consensus
        consensus = self.aggregate_signals(outputs)

        return {
            "symbol": symbol,
            "individual_analyses": {
                name: output.to_dict() for name, output in outputs.items()
            },
            "consensus": consensus,
            "request_id": request_id,
        }


# =============================================================================
# Convenience Functions
# =============================================================================

async def run_analyst_team(
    symbol: str,
    request_id: Optional[str] = None,
    model_provider: str = "openai",
    model_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Convenience function to run the analyst team.

    Args:
        symbol: Stock symbol to analyze
        request_id: Request ID for tracking
        model_provider: LLM provider
        model_name: Model name

    Returns:
        Complete analysis results
    """
    orchestrator = AnalystTeamOrchestrator(model_provider, model_name)
    return await orchestrator.analyze(symbol, request_id)
