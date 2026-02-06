# =============================================================================
# agents/researcher_team/discussion.py
# =============================================================================
"""
Research Discussion mechanism.

Facilitates a structured debate between bullish and bearish researchers
to reach a consensus recommendation.
"""
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import AgentOutput, AgentSignal
from agents.llm_factory import create_llm
from config.logging import get_logger


logger = get_logger(__name__)


MODERATOR_PROMPT = """You are a neutral Investment Committee Moderator.

Your role is to:
1. Facilitate a structured debate between bull and bear researchers
2. Identify the strongest arguments from each side
3. Determine which side has the more compelling case
4. Reach a consensus recommendation

You will moderate a 3-round discussion:
- Round 1: Initial positions (bull and bear cases)
- Round 2: Rebuttals (each side responds to the other)
- Round 3: Final arguments and synthesis

After the discussion, provide:
1. Summary of key bull arguments
2. Summary of key bear arguments
3. Which arguments were most compelling and why
4. CONSENSUS RECOMMENDATION: STRONG BUY, BUY, HOLD, SELL, or STRONG SELL
5. CONFIDENCE LEVEL: 0-100%
6. REASONING: Why this is the final recommendation

Be objective and base your decision on the strength of arguments, not on bias.
"""


class ResearchDiscussion:
    """
    Manages a structured discussion between bull and bear researchers.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
        num_rounds: int = 2,
    ):
        """
        Initialize the discussion.

        Args:
            model_provider: LLM provider
            model_name: Model name
            num_rounds: Number of rebuttal rounds (default 2)
        """
        self.model_provider = model_provider
        self.model_name = model_name
        self.num_rounds = num_rounds

    async def run_discussion(
        self,
        symbol: str,
        bull_case: AgentOutput,
        bear_case: AgentOutput,
    ) -> Dict[str, Any]:
        """
        Run a structured discussion between bull and bear cases.

        Args:
            symbol: Stock symbol
            bull_case: Output from bullish researcher
            bear_case: Output from bearish researcher

        Returns:
            Discussion results with consensus recommendation
        """
        from utils.agent_tracking import track_agent_run

        async with track_agent_run(
            agent_name="researcher.discussion",
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            try:
                llm = create_llm(
                    provider=self.model_provider,
                    model=self.model_name,
                )

                discussion_log = []

                # Round 1: Initial positions
                discussion_log.append({
                    "round": 1,
                    "phase": "initial_positions",
                    "bull": bull_case.analysis,
                    "bear": bear_case.analysis,
                })

                # Round 2: Rebuttals
                rebuttal_prompt = f"""
You are moderating a debate about {symbol}.

BULL CASE:
{bull_case.analysis}

BEAR CASE:
{bear_case.analysis}

Generate rebuttals for each side. The bull should counter the bear's arguments,
and the bear should counter the bull's arguments.

Format:
BULL REBUTTAL:
[Bull's response to bear arguments]

BEAR REBUTTAL:
[Bear's response to bull arguments]
"""

                messages = [
                    SystemMessage(content="You are facilitating an investment debate."),
                    HumanMessage(content=rebuttal_prompt),
                ]

                rebuttal_response = await llm.ainvoke(messages)
                tracker.record_result(rebuttal_response)

                discussion_log.append({
                    "round": 2,
                    "phase": "rebuttals",
                    "content": rebuttal_response.content,
                })

                # Final synthesis
                synthesis_prompt = f"""
{MODERATOR_PROMPT}

DISCUSSION SUMMARY FOR {symbol}:

=== INITIAL POSITIONS ===

BULL CASE:
{bull_case.analysis}

BEAR CASE:
{bear_case.analysis}

=== REBUTTALS ===
{rebuttal_response.content}

=== YOUR TASK ===

Now synthesize the discussion and provide your FINAL CONSENSUS RECOMMENDATION.

You MUST include:
1. Key bull arguments summary
2. Key bear arguments summary
3. Analysis of which side has stronger arguments
4. CONSENSUS: [STRONG BUY / BUY / HOLD / SELL / STRONG SELL]
5. CONFIDENCE: [0-100]%
6. REASONING: [Your final reasoning]
"""

                synthesis_messages = [
                    SystemMessage(content=MODERATOR_PROMPT),
                    HumanMessage(content=synthesis_prompt),
                ]

                synthesis_response = await llm.ainvoke(synthesis_messages)
                tracker.record_result(synthesis_response)

                synthesis_text = synthesis_response.content

                discussion_log.append({
                    "round": 3,
                    "phase": "synthesis",
                    "content": synthesis_text,
                })

                # Parse final recommendation
                consensus_signal = self._parse_consensus(synthesis_text)
                confidence = self._parse_confidence(synthesis_text)

                return {
                    "symbol": symbol,
                    "consensus_signal": consensus_signal,
                    "consensus_confidence": confidence,
                    "synthesis": synthesis_text,
                    "discussion_log": discussion_log,
                    "bull_summary": bull_case.analysis[:500],
                    "bear_summary": bear_case.analysis[:500],
                }

            except Exception as e:
                logger.error(
                    "discussion_failed",
                    symbol=symbol,
                    error=str(e),
                )

                return {
                    "symbol": symbol,
                    "consensus_signal": AgentSignal.HOLD,
                    "consensus_confidence": 0.0,
                    "synthesis": f"Discussion failed: {str(e)}",
                    "error": str(e),
                }

    def _parse_consensus(self, text: str) -> AgentSignal:
        """Parse consensus signal from synthesis text."""
        text_lower = text.lower()

        # Look for explicit consensus
        if "consensus: strong buy" in text_lower or "strong buy" in text_lower.split("consensus")[-1][:50]:
            return AgentSignal.STRONG_BUY
        elif "consensus: strong sell" in text_lower or "strong sell" in text_lower.split("consensus")[-1][:50]:
            return AgentSignal.STRONG_SELL
        elif "consensus: buy" in text_lower:
            return AgentSignal.BUY
        elif "consensus: sell" in text_lower:
            return AgentSignal.SELL
        elif "consensus: hold" in text_lower:
            return AgentSignal.HOLD

        # Fallback to general analysis
        buy_indicators = text_lower.count("bullish") + text_lower.count("upside") + text_lower.count("buy")
        sell_indicators = text_lower.count("bearish") + text_lower.count("downside") + text_lower.count("sell")

        if buy_indicators > sell_indicators * 1.5:
            return AgentSignal.BUY
        elif sell_indicators > buy_indicators * 1.5:
            return AgentSignal.SELL

        return AgentSignal.HOLD

    def _parse_confidence(self, text: str) -> float:
        """Parse confidence from synthesis text."""
        import re

        # Look for explicit confidence
        match = re.search(r'confidence[:\s]+(\d{1,3})\s*%', text.lower())
        if match:
            return min(1.0, int(match.group(1)) / 100)

        match = re.search(r'(\d{1,3})\s*%\s*confidence', text.lower())
        if match:
            return min(1.0, int(match.group(1)) / 100)

        # Default moderate confidence
        return 0.5
