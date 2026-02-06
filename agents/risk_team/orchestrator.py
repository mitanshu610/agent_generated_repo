# =============================================================================
# agents/risk_team/orchestrator.py
# =============================================================================
"""
Risk Team Orchestrator.

Coordinates risk assessments from multiple risk profiles.
"""
import asyncio
from typing import Any, Dict, List, Optional

from agents.base import AgentOutput, AgentSignal
from agents.risk_team.aggressive_profile import AggressiveRiskProfile
from agents.risk_team.neutral_profile import NeutralRiskProfile
from agents.risk_team.conservative_profile import ConservativeRiskProfile
from config.logging import get_logger


logger = get_logger(__name__)


class RiskTeamOrchestrator:
    """
    Orchestrates risk assessments from all risk profiles.

    Can run a specific profile or all profiles for comparison.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        """Initialize orchestrator with all risk profiles."""
        self.model_provider = model_provider
        self.model_name = model_name

        self.profiles = {
            "aggressive": AggressiveRiskProfile(model_provider, model_name),
            "neutral": NeutralRiskProfile(model_provider, model_name),
            "conservative": ConservativeRiskProfile(model_provider, model_name),
        }

    async def assess_risk(
        self,
        symbol: str,
        proposal: Dict[str, Any],
        portfolio: Dict[str, Any],
        profile: str = "neutral",
    ) -> AgentOutput:
        """
        Assess risk using a specific profile.

        Args:
            symbol: Stock symbol
            proposal: Trading proposal
            portfolio: Current portfolio state
            profile: Risk profile to use (aggressive, neutral, conservative)

        Returns:
            Risk assessment output
        """
        if profile not in self.profiles:
            raise ValueError(f"Unknown risk profile: {profile}")

        risk_agent = self.profiles[profile]
        return await risk_agent.assess_risk(symbol, proposal, portfolio)

    async def assess_all_profiles(
        self,
        symbol: str,
        proposal: Dict[str, Any],
        portfolio: Dict[str, Any],
    ) -> Dict[str, AgentOutput]:
        """
        Assess risk using all profiles in parallel.

        Args:
            symbol: Stock symbol
            proposal: Trading proposal
            portfolio: Current portfolio state

        Returns:
            Dictionary of profile names to assessments
        """
        logger.info(
            "risk_assessment_starting",
            symbol=symbol,
        )

        async def assess_profile(name: str, agent):
            try:
                return name, await agent.assess_risk(symbol, proposal, portfolio)
            except Exception as e:
                logger.error(
                    "risk_assessment_failed",
                    profile=name,
                    error=str(e),
                )
                return name, AgentOutput(
                    agent_name=agent.full_name,
                    role=agent.role,
                    signal=AgentSignal.HOLD,
                    confidence=0.0,
                    analysis=f"Assessment failed: {str(e)}",
                    data={"error": str(e)},
                )

        tasks = [
            assess_profile(name, agent)
            for name, agent in self.profiles.items()
        ]

        results = await asyncio.gather(*tasks)

        assessments = {}
        for name, output in results:
            assessments[name] = output

        logger.info(
            "risk_assessment_completed",
            symbol=symbol,
            profiles=list(assessments.keys()),
        )

        return assessments

    def select_profile_recommendation(
        self,
        assessments: Dict[str, AgentOutput],
        user_profile: str = "neutral",
    ) -> Dict[str, Any]:
        """
        Select the final recommendation based on user's preferred profile.

        Args:
            assessments: All profile assessments
            user_profile: User's preferred risk profile

        Returns:
            Final recommendation
        """
        primary = assessments.get(user_profile)

        if not primary:
            primary = assessments.get("neutral")

        # Check if all profiles agree
        approved_count = sum(
            1 for a in assessments.values()
            if a.data.get("approved", False)
        )

        consensus = "strong" if approved_count == 3 else "moderate" if approved_count >= 2 else "weak"

        return {
            "recommended_profile": user_profile,
            "recommendation": primary.to_dict() if primary else None,
            "all_assessments": {
                name: {
                    "approved": a.data.get("approved", False),
                    "shares": a.data.get("shares", 0),
                    "stop_loss": a.data.get("stop_loss"),
                    "position_percent": a.data.get("position_percent"),
                }
                for name, a in assessments.items()
            },
            "consensus": consensus,
            "approved_by": [
                name for name, a in assessments.items()
                if a.data.get("approved", False)
            ],
        }


# =============================================================================
# Convenience Function
# =============================================================================

async def assess_risk(
    symbol: str,
    proposal: Dict[str, Any],
    portfolio: Dict[str, Any],
    profile: str = "neutral",
    model_provider: str = "openai",
    model_name: Optional[str] = None,
) -> AgentOutput:
    """
    Convenience function for risk assessment.

    Args:
        symbol: Stock symbol
        proposal: Trading proposal
        portfolio: Portfolio state
        profile: Risk profile
        model_provider: LLM provider
        model_name: Model name

    Returns:
        Risk assessment output
    """
    orchestrator = RiskTeamOrchestrator(model_provider, model_name)
    return await orchestrator.assess_risk(symbol, proposal, portfolio, profile)
