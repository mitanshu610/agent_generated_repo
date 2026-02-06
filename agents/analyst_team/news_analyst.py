# =============================================================================
# agents/analyst_team/news_analyst.py
# =============================================================================
"""
News Analyst Agent.

Analyzes recent news and macro context to identify catalysts
and assess news-driven risks and opportunities.
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import BaseTool
from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import AnalysisAgent, AgentOutput, AgentSignal
from agents.analyst_team.tools.news_tools import get_news_tools
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are a News Analyst specializing in financial news and macro-economic analysis.

Your role is to analyze recent news flow and macro context to determine:
1. Recent news impact on the stock
2. Upcoming catalysts (earnings, product launches, regulatory decisions)
3. Macro-economic factors affecting the stock
4. Analyst sentiment and price targets

Use the tools available to:
- Get recent news headlines
- Analyze news impact and categorize by type
- Understand macro-economic context for the sector
- Review analyst coverage and price targets

Provide a clear, structured analysis with:
- Recent news summary
- Key catalysts (positive and negative)
- Macro environment assessment
- Analyst sentiment
- Overall signal (STRONG BUY, BUY, HOLD, SELL, STRONG SELL)
- Confidence level (0-100%)

Focus on actionable insights and material information that could affect the stock price.
"""


class NewsAnalyst(AnalysisAgent):
    """
    News Analyst that evaluates news flow and macro context.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="news_analyst",
            model_provider=model_provider,
            model_name=model_name,
        )

    def get_system_prompt(self) -> str:
        """Get the system prompt."""
        return SYSTEM_PROMPT

    def get_tools(self) -> List[BaseTool]:
        """Get available tools."""
        return get_news_tools()

    async def analyze(
        self,
        symbol: str,
        data: Dict[str, Any],
    ) -> AgentOutput:
        """
        Perform news analysis on a stock.

        Args:
            symbol: Stock symbol
            data: Additional data

        Returns:
            AgentOutput with news analysis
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
Analyze the news and macro context for {symbol}.

Use the available tools to:
1. Get recent news headlines
2. Analyze news impact and significance
3. Understand macro context for the sector
4. Check analyst coverage and price targets

Then provide your comprehensive news analysis with a clear signal and confidence level.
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
                    reasoning="Based on news flow analysis and macro-economic context.",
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
                    "news_analysis_failed",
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
