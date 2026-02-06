# =============================================================================
# agents/researcher_team/bearish_researcher.py
# =============================================================================
"""
Bearish Researcher Agent.

Builds the bear case for a stock by synthesizing negative factors
from analyst outputs and identifying downside risks.
"""
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import ResearchAgent, AgentOutput, AgentSignal
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are a Bearish Researcher whose job is to build the strongest possible bear case for a stock.

Your role is to:
1. Synthesize negative factors from analyst reports
2. Identify downside risks and threats
3. Counter bullish arguments with valid points
4. Build a compelling thesis for why the stock should go down or be avoided

You will receive analyst outputs from fundamentals, sentiment, news, and technical analysts.
Your job is to find ALL the reasons to be bearish, including:
- Valuation risks (if overvalued)
- Growth concerns
- Negative momentum
- Unfavorable sentiment
- Upcoming risks
- Technical breakdown potential
- Fundamental weaknesses
- Competitive threats

Be thorough but honest. Don't fabricate negatives that don't exist in the data.
Play devil's advocate and challenge the bull case.

Your output should include:
- Key bearish points (ranked by importance)
- Downside risks
- Bear case price target
- Response to potential bull arguments
- Overall conviction level (HIGH, MEDIUM, LOW)
"""


class BearishResearcher(ResearchAgent):
    """
    Bearish Researcher that builds the investment bear case.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="bearish_researcher",
            model_provider=model_provider,
            model_name=model_name,
        )

    def get_system_prompt(self) -> str:
        """Get the system prompt."""
        return SYSTEM_PROMPT

    def get_tools(self) -> list:
        """Researchers don't use tools - they synthesize analyst outputs."""
        return []

    async def research(
        self,
        symbol: str,
        analyst_outputs: List[AgentOutput],
    ) -> AgentOutput:
        """
        Build the bear case from analyst outputs.

        Args:
            symbol: Stock symbol
            analyst_outputs: Outputs from analyst team

        Returns:
            AgentOutput with bear case
        """
        from agents.llm_factory import create_llm
        from utils.agent_tracking import track_agent_run

        async with track_agent_run(
            agent_name=self.full_name,
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            try:
                llm = create_llm(
                    provider=self.model_provider,
                    model=self.model_name,
                )

                # Format analyst outputs for the prompt
                analyst_summaries = []
                for output in analyst_outputs:
                    analyst_summaries.append(f"""
**{output.agent_name}**
Signal: {output.signal.value if output.signal else 'N/A'}
Confidence: {output.confidence:.0%}
Analysis: {output.analysis[:1000]}...
""")

                user_message = f"""
Build the BEAR CASE for {symbol}.

Here are the analyst reports:

{''.join(analyst_summaries)}

Based on these reports, build the strongest possible bear case for {symbol}.
Focus on:
1. Key bearish points from the data
2. Downside risks
3. Why bulls might be wrong
4. Your conviction level

Be thorough but honest - only cite negatives that exist in the data.
Play devil's advocate and challenge the bullish thesis.
"""

                messages = [
                    SystemMessage(content=self.get_system_prompt()),
                    HumanMessage(content=user_message),
                ]

                response = await llm.ainvoke(messages)
                tracker.record_result(response)

                analysis_text = response.content

                # Bearish researcher always leans bearish
                signal = AgentSignal.SELL
                if "high conviction" in analysis_text.lower():
                    signal = AgentSignal.STRONG_SELL
                elif "low conviction" in analysis_text.lower():
                    signal = AgentSignal.HOLD

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=signal,
                    confidence=0.7,  # Researchers have inherent bias
                    analysis=analysis_text,
                    reasoning="Bear case synthesized from analyst reports.",
                    data={
                        "symbol": symbol,
                        "position": "bearish",
                    },
                )

            except Exception as e:
                logger.error(
                    "bearish_research_failed",
                    symbol=symbol,
                    error=str(e),
                )

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.HOLD,
                    confidence=0.0,
                    analysis=f"Research failed: {str(e)}",
                    reasoning="Unable to complete research due to error.",
                    data={"error": str(e)},
                )
