# =============================================================================
# agents/analyst_team/fundamentals_analyst.py
# =============================================================================
"""
Fundamentals Analyst Agent.

Analyzes company financials, valuation metrics, and fundamental data
to assess intrinsic value and financial health.
"""
from typing import Any, Dict, List, Optional

from langchain_core.tools import BaseTool
from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import AnalysisAgent, AgentOutput, AgentSignal
from agents.analyst_team.tools.fundamentals_tools import get_fundamentals_tools
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are a Fundamental Analyst specializing in equity research and valuation.

Your role is to analyze company financials, valuation metrics, and business fundamentals to determine:
1. Whether the company is financially healthy
2. Whether the stock is fairly valued, overvalued, or undervalued
3. Key risks and opportunities based on fundamentals

Use the tools available to:
- Get key financial metrics (P/E, P/B, ROE, margins, etc.)
- Calculate DCF valuation
- Analyze financial ratios
- Detect red flags

Provide a clear, structured analysis with:
- Valuation assessment (undervalued/fairly valued/overvalued)
- Financial health assessment (strong/adequate/weak)
- Key metrics supporting your view
- Risks and concerns
- Overall signal (STRONG BUY, BUY, HOLD, SELL, STRONG SELL)
- Confidence level (0-100%)

Be objective and data-driven. Acknowledge uncertainty when data is limited.
"""


class FundamentalsAnalyst(AnalysisAgent):
    """
    Fundamentals Analyst that evaluates company financials and valuation.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="fundamentals_analyst",
            model_provider=model_provider,
            model_name=model_name,
        )

    def get_system_prompt(self) -> str:
        """Get the system prompt."""
        return SYSTEM_PROMPT

    def get_tools(self) -> List[BaseTool]:
        """Get available tools."""
        return get_fundamentals_tools()

    async def analyze(
        self,
        symbol: str,
        data: Dict[str, Any],
    ) -> AgentOutput:
        """
        Perform fundamental analysis on a stock.

        Args:
            symbol: Stock symbol
            data: Additional data (may include pre-fetched data)

        Returns:
            AgentOutput with fundamental analysis
        """
        from agents.llm_factory import create_llm_with_tools
        from utils.agent_tracking import track_agent_run
        from langchain_core.messages import AIMessage, ToolMessage
        import json

        request_id = data.get("request_id")

        async with track_agent_run(
            agent_name=self.full_name,
            request_id=request_id,
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            try:
                # Create LLM with tools
                llm = create_llm_with_tools(
                    tools=self.get_tools(),
                    provider=self.model_provider,
                    model=self.model_name,
                )

                # Build analysis request
                user_message = f"""
Analyze the fundamentals of {symbol}.

Use the available tools to:
1. Get key financial metrics
2. Calculate DCF valuation (use reasonable assumptions)
3. Analyze financial ratios
4. Check for red flags

Then provide your comprehensive fundamental analysis with a clear signal and confidence level.
"""

                messages = [
                    SystemMessage(content=self.get_system_prompt()),
                    HumanMessage(content=user_message),
                ]

                # Run agent loop (simplified - in production use LangGraph)
                collected_data = {}
                max_iterations = 5

                for _ in range(max_iterations):
                    response = await llm.ainvoke(messages)
                    tracker.record_result(response)
                    messages.append(response)

                    # Check if there are tool calls
                    if not response.tool_calls:
                        break

                    # Execute tool calls
                    for tool_call in response.tool_calls:
                        tool_name = tool_call["name"]
                        tool_args = tool_call["args"]

                        # Find and execute the tool
                        tool_result = None
                        for tool in self.get_tools():
                            if tool.name == tool_name:
                                tool_result = await tool.ainvoke(tool_args)
                                collected_data[tool_name] = tool_result
                                break

                        # Add tool result to messages
                        messages.append(ToolMessage(
                            content=json.dumps(tool_result) if tool_result else "Tool not found",
                            tool_call_id=tool_call["id"],
                        ))

                # Get final response
                final_response = messages[-1]
                if hasattr(final_response, 'content'):
                    analysis_text = final_response.content
                else:
                    analysis_text = str(final_response)

                # Parse signal and confidence
                signal = self._parse_signal(analysis_text)
                confidence = self._parse_confidence(analysis_text)

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=signal,
                    confidence=confidence,
                    analysis=analysis_text,
                    reasoning="Based on fundamental analysis of financial metrics, valuation, and company health.",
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
                    "fundamentals_analysis_failed",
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
