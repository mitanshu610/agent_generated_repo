# =============================================================================
# agents/researcher_team/bullish_researcher.py
# =============================================================================
"""
Bullish Researcher Agent.

Builds the bull case for a stock by synthesizing positive factors
from analyst outputs and identifying upside catalysts.
"""
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import ResearchAgent, AgentOutput, AgentSignal
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are a Bullish Researcher whose job is to build the strongest possible bull case for a stock.

Your role is to:
1. Synthesize positive factors from analyst reports
2. Identify upside catalysts and opportunities
3. Counter bearish arguments with valid points
4. Build a compelling investment thesis for why the stock should go up

You will receive analyst outputs from fundamentals, sentiment, news, and technical analysts.
Your job is to find ALL the reasons to be bullish, including:
- Valuation opportunities (if undervalued)
- Growth potential
- Positive momentum
- Favorable sentiment
- Upcoming catalysts
- Technical breakout potential
- Strong fundamentals

Be thorough but honest. Don't fabricate positives that don't exist in the data.
Present your bull case in a structured, compelling manner.

Your output should include:
- Key bullish points (ranked by importance)
- Upside catalysts
- Target price justification
- Response to potential bear arguments
- Overall conviction level (HIGH, MEDIUM, LOW)
"""


class BullishResearcher(ResearchAgent):
    """
    Bullish Researcher that builds the investment bull case.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="bullish_researcher",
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
        Build the bull case from analyst outputs.

        Args:
            symbol: Stock symbol
            analyst_outputs: Outputs from analyst team

        Returns:
            AgentOutput with bull case
        """
        from agents.llm_factory import create_llm
        from utils.agent_tracking import track_agent_run

        request_id = None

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
Build the BULL CASE for {symbol}.

Here are the analyst reports:

{''.join(analyst_summaries)}

Based on these reports, build the strongest possible bull case for {symbol}.
Focus on:
1. Key bullish points from the data
2. Upside catalysts
3. Why bears might be wrong
4. Your conviction level

Be thorough but honest - only cite positives that exist in the data.
"""

                messages = [
                    SystemMessage(content=self.get_system_prompt()),
                    HumanMessage(content=user_message),
                ]

                response = await llm.ainvoke(messages)
                tracker.record_result(response)

                analysis_text = response.content

                # Bullish researcher always leans bullish
                signal = AgentSignal.BUY
                if "high conviction" in analysis_text.lower():
                    signal = AgentSignal.STRONG_BUY
                elif "low conviction" in analysis_text.lower():
                    signal = AgentSignal.HOLD

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=signal,
                    confidence=0.7,  # Researchers have inherent bias
                    analysis=analysis_text,
                    reasoning="Bull case synthesized from analyst reports.",
                    data={
                        "symbol": symbol,
                        "position": "bullish",
                    },
                )

            except Exception as e:
                logger.error(
                    "bullish_research_failed",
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
