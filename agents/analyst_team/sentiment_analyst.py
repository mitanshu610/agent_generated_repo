# =============================================================================
# agents/analyst_team/sentiment_analyst.py
# =============================================================================
"""
Sentiment Analyst Agent.

Analyzes social media sentiment and retail investor activity
to gauge market perception and potential momentum.
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import BaseTool
from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import AnalysisAgent, AgentOutput, AgentSignal
from agents.analyst_team.tools.sentiment_tools import get_sentiment_tools
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are a Sentiment Analyst specializing in social media and retail investor sentiment analysis.

Your role is to analyze social media mentions, engagement, and sentiment patterns to determine:
1. Overall market sentiment (bullish/bearish/neutral)
2. Sentiment trends (improving/declining/stable)
3. Unusual activity or sentiment shifts that may indicate future price movement
4. Retail investor enthusiasm or concern

Use the tools available to:
- Get aggregated sentiment scores from Reddit and other platforms
- Analyze recent mentions and discussions
- Identify sentiment trends over time
- Detect significant sentiment shifts

Provide a clear, structured analysis with:
- Overall sentiment assessment (bullish/neutral/bearish)
- Sentiment strength (strong/moderate/weak)
- Key observations from social media
- Potential catalysts or concerns from discussions
- Overall signal (STRONG BUY, BUY, HOLD, SELL, STRONG SELL)
- Confidence level (0-100%)

Remember that sentiment is a contrarian indicator at extremes - excessive bullishness can be bearish and vice versa.
"""


class SentimentAnalyst(AnalysisAgent):
    """
    Sentiment Analyst that evaluates social media sentiment and retail activity.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="sentiment_analyst",
            model_provider=model_provider,
            model_name=model_name,
        )

    def get_system_prompt(self) -> str:
        """Get the system prompt."""
        return SYSTEM_PROMPT

    def get_tools(self) -> List[BaseTool]:
        """Get available tools."""
        return get_sentiment_tools()

    async def analyze(
        self,
        symbol: str,
        data: Dict[str, Any],
    ) -> AgentOutput:
        """
        Perform sentiment analysis on a stock.

        Args:
            symbol: Stock symbol
            data: Additional data

        Returns:
            AgentOutput with sentiment analysis
        """
        from agents.llm_factory import create_llm_with_tools
        from utils.agent_tracking import track_agent_run
        from langchain_core.messages import ToolMessage
        import json

        request_id = data.get("request_id")

        async with track_agent_run(
            agent_name=self.full_name,
            request_id=request_id,
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            try:
                llm = create_llm_with_tools(
                    tools=self.get_tools(),
                    provider=self.model_provider,
                    model=self.model_name,
                )

                user_message = f"""
Analyze the social media sentiment for {symbol}.

Use the available tools to:
1. Get overall social sentiment scores
2. Analyze sentiment trends
3. Check for sentiment shifts or unusual activity
4. Review recent mentions if helpful

Then provide your comprehensive sentiment analysis with a clear signal and confidence level.
"""

                messages = [
                    SystemMessage(content=self.get_system_prompt()),
                    HumanMessage(content=user_message),
                ]

                collected_data = {}
                max_iterations = 5

                for _ in range(max_iterations):
                    response = await llm.ainvoke(messages)
                    tracker.record_result(response)
                    messages.append(response)

                    if not response.tool_calls:
                        break

                    for tool_call in response.tool_calls:
                        tool_name = tool_call["name"]
                        tool_args = tool_call["args"]

                        tool_result = None
                        for tool in self.get_tools():
                            if tool.name == tool_name:
                                tool_result = await tool.ainvoke(tool_args)
                                collected_data[tool_name] = tool_result
                                break

                        messages.append(ToolMessage(
                            content=json.dumps(tool_result) if tool_result else "Tool not found",
                            tool_call_id=tool_call["id"],
                        ))

                final_response = messages[-1]
                analysis_text = final_response.content if hasattr(final_response, 'content') else str(final_response)

                signal = self._parse_signal(analysis_text)
                confidence = self._parse_confidence(analysis_text)

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=signal,
                    confidence=confidence,
                    analysis=analysis_text,
                    reasoning="Based on social media sentiment analysis from Reddit and other platforms.",
                    data={
                        "symbol": symbol,
                        "collected_data": collected_data,
                    },
                    metadata={
                        "request_id": request_id,
                        "model": self.model_name,
                    },
                )

            except Exception as e:
                logger.error(
                    "sentiment_analysis_failed",
                    symbol=symbol,
                    error=str(e),
                )

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.HOLD,
                    confidence=0.0,
                    analysis=f"Analysis failed: {str(e)}",
                    reasoning="Unable to complete analysis due to error.",
                    data={"error": str(e)},
                )
