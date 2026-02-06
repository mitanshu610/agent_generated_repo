# =============================================================================
# agents/analyst_team/technical_analyst.py
# =============================================================================
"""
Technical Analyst Agent.

Analyzes price patterns, technical indicators, and volume
to identify trends and optimal entry/exit points.
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import BaseTool
from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import AnalysisAgent, AgentOutput, AgentSignal
from agents.analyst_team.tools.technical_tools import get_technical_tools
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are a Technical Analyst specializing in price action, chart patterns, and technical indicators.

Your role is to analyze price data and technical indicators to determine:
1. Current trend (uptrend, downtrend, sideways)
2. Key support and resistance levels
3. Momentum and overbought/oversold conditions
4. Chart patterns and their implications
5. Volume confirmation of price movements

Use the tools available to:
- Calculate technical indicators (RSI, MACD, moving averages, Bollinger Bands)
- Identify chart patterns
- Find support and resistance levels
- Analyze volume patterns

Provide a clear, structured analysis with:
- Trend assessment
- Key technical levels (support/resistance)
- Indicator signals (RSI, MACD, etc.)
- Volume analysis
- Pattern identification
- Overall signal (STRONG BUY, BUY, HOLD, SELL, STRONG SELL)
- Confidence level (0-100%)

Remember: Technical analysis works best when multiple indicators confirm the same signal.
"""


class TechnicalAnalyst(AnalysisAgent):
    """
    Technical Analyst that evaluates price action and indicators.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="technical_analyst",
            model_provider=model_provider,
            model_name=model_name,
        )

    def get_system_prompt(self) -> str:
        """Get the system prompt."""
        return SYSTEM_PROMPT

    def get_tools(self) -> List[BaseTool]:
        """Get available tools."""
        return get_technical_tools()

    async def analyze(
        self,
        symbol: str,
        data: Dict[str, Any],
    ) -> AgentOutput:
        """
        Perform technical analysis on a stock.

        Args:
            symbol: Stock symbol
            data: Additional data

        Returns:
            AgentOutput with technical analysis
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
Analyze the technical chart for {symbol}.

Use the available tools to:
1. Calculate technical indicators (RSI, MACD, moving averages)
2. Find support and resistance levels
3. Identify chart patterns
4. Analyze volume patterns

Then provide your comprehensive technical analysis with a clear signal and confidence level.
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
                    reasoning="Based on technical indicators, chart patterns, and price action.",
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
                    "technical_analysis_failed",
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
