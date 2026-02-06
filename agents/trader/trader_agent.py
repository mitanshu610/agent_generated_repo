# =============================================================================
# agents/trader/trader_agent.py
# =============================================================================
"""
Trader Agent.

Synthesizes all analysis into actionable trading proposals.
Uses deep thinking to create well-reasoned trade recommendations.
"""
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

from langchain_core.messages import HumanMessage, SystemMessage

from agents.base import BaseAgent, AgentOutput, AgentRole, AgentSignal
from agents.llm_factory import create_llm
from config.logging import get_logger


logger = get_logger(__name__)


SYSTEM_PROMPT = """You are a Senior Trader responsible for creating trading proposals.

Your role is to synthesize all available analysis and create actionable trade recommendations:

1. Review analyst team outputs (fundamentals, sentiment, news, technical)
2. Consider researcher consensus (bull vs bear debate outcome)
3. Account for risk assessment recommendations
4. Create a specific, actionable trading proposal

Your trading proposal MUST include:
- ACTION: BUY, SELL, or HOLD
- SYMBOL: The stock ticker
- ENTRY_PRICE: Specific entry price or range
- SHARES: Number of shares (based on risk assessment)
- STOP_LOSS: Specific stop loss price
- TARGET_PRICE: Price target for taking profits
- TIMEFRAME: Expected holding period
- CONVICTION: HIGH, MEDIUM, or LOW
- RATIONALE: Clear reasoning for the trade

Be specific and actionable. Vague recommendations are not helpful.
Consider risk/reward ratio - aim for at least 2:1.
"""


@dataclass
class TradingProposal:
    """Structured trading proposal."""
    action: str  # BUY, SELL, HOLD
    symbol: str
    entry_price: float
    shares: int
    stop_loss: float
    target_price: float
    timeframe: str
    conviction: str  # HIGH, MEDIUM, LOW
    rationale: str
    risk_reward_ratio: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "symbol": self.symbol,
            "entry_price": self.entry_price,
            "shares": self.shares,
            "stop_loss": self.stop_loss,
            "target_price": self.target_price,
            "timeframe": self.timeframe,
            "conviction": self.conviction,
            "rationale": self.rationale,
            "risk_reward_ratio": self.risk_reward_ratio,
            "metadata": self.metadata,
        }


class TraderAgent(BaseAgent):
    """
    Trader agent that creates trading proposals from analysis.
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="trader",
            role=AgentRole.TRADER,
            model_provider=model_provider,
            model_name=model_name,
        )

    def get_system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def get_tools(self) -> list:
        return []  # Trader synthesizes, doesn't fetch

    async def run(
        self,
        input_data: Dict[str, Any],
        **kwargs,
    ) -> AgentOutput:
        """Run the trader agent to create a proposal."""
        return await self.create_proposal(input_data)

    async def create_proposal(
        self,
        analysis_data: Dict[str, Any],
    ) -> AgentOutput:
        """
        Create a trading proposal from analysis data.

        Args:
            analysis_data: Combined analysis from all teams

        Returns:
            AgentOutput with trading proposal
        """
        from utils.agent_tracking import track_agent_run

        symbol = analysis_data.get("symbol", "UNKNOWN")
        request_id = analysis_data.get("request_id")

        async with track_agent_run(
            agent_name=self.full_name,
            request_id=request_id,
            model=self.model_name,
            provider=self.model_provider,
        ) as tracker:
            try:
                llm = create_llm(
                    provider=self.model_provider,
                    model=self.model_name,
                )

                # Format analysis for the prompt
                analyst_summary = self._format_analyst_data(analysis_data.get("analyst_outputs", {}))
                researcher_summary = self._format_researcher_data(analysis_data.get("researcher_output", {}))
                risk_summary = self._format_risk_data(analysis_data.get("risk_assessment", {}))

                user_message = f"""
Create a trading proposal for {symbol}.

=== ANALYST TEAM SUMMARY ===
{analyst_summary}

=== RESEARCHER CONSENSUS ===
{researcher_summary}

=== RISK ASSESSMENT ===
{risk_summary}

Based on all this analysis, create a specific trading proposal.

Your response MUST include these exact fields:
ACTION: [BUY/SELL/HOLD]
SYMBOL: {symbol}
ENTRY_PRICE: $[price]
SHARES: [number]
STOP_LOSS: $[price]
TARGET_PRICE: $[price]
TIMEFRAME: [days/weeks/months]
CONVICTION: [HIGH/MEDIUM/LOW]
RATIONALE: [your reasoning]
"""

                messages = [
                    SystemMessage(content=self.get_system_prompt()),
                    HumanMessage(content=user_message),
                ]

                response = await llm.ainvoke(messages)
                tracker.record_result(response)

                proposal_text = response.content

                # Parse the proposal
                proposal = self._parse_proposal(symbol, proposal_text, analysis_data)

                # Determine signal from action
                action = proposal.action.upper()
                signal = AgentSignal.HOLD
                if action == "BUY":
                    signal = AgentSignal.STRONG_BUY if proposal.conviction == "HIGH" else AgentSignal.BUY
                elif action == "SELL":
                    signal = AgentSignal.STRONG_SELL if proposal.conviction == "HIGH" else AgentSignal.SELL

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=signal,
                    confidence=0.9 if proposal.conviction == "HIGH" else 0.7 if proposal.conviction == "MEDIUM" else 0.5,
                    analysis=proposal_text,
                    reasoning=proposal.rationale,
                    data={
                        "proposal": proposal.to_dict(),
                        "symbol": symbol,
                    },
                    metadata={
                        "request_id": request_id,
                    },
                )

            except Exception as e:
                logger.error(
                    "trader_proposal_failed",
                    symbol=symbol,
                    error=str(e),
                )

                return AgentOutput(
                    agent_name=self.full_name,
                    role=self.role,
                    signal=AgentSignal.HOLD,
                    confidence=0.0,
                    analysis=f"Failed to create proposal: {str(e)}",
                    reasoning="Error during proposal creation",
                    data={"error": str(e)},
                )

    def _format_analyst_data(self, analyst_outputs: Dict) -> str:
        """Format analyst outputs for the prompt."""
        if not analyst_outputs:
            return "No analyst data available."

        lines = []
        for name, output in analyst_outputs.items():
            if isinstance(output, dict):
                signal = output.get("signal", "N/A")
                confidence = output.get("confidence", 0)
                analysis = output.get("analysis", "")[:300]
            else:
                signal = output.signal.value if hasattr(output, 'signal') and output.signal else "N/A"
                confidence = output.confidence if hasattr(output, 'confidence') else 0
                analysis = output.analysis[:300] if hasattr(output, 'analysis') else ""

            lines.append(f"{name}: {signal} ({confidence:.0%} confidence)\n{analysis}...\n")

        return "\n".join(lines)

    def _format_researcher_data(self, researcher_output: Dict) -> str:
        """Format researcher output for the prompt."""
        if not researcher_output:
            return "No researcher data available."

        consensus = researcher_output.get("consensus_signal", "HOLD")
        confidence = researcher_output.get("consensus_confidence", 0.5)
        synthesis = researcher_output.get("discussion", {}).get("synthesis", "")[:500]

        return f"Consensus: {consensus} ({confidence:.0%} confidence)\n{synthesis}..."

    def _format_risk_data(self, risk_assessment: Dict) -> str:
        """Format risk assessment for the prompt."""
        if not risk_assessment:
            return "No risk assessment available."

        if isinstance(risk_assessment, dict) and "data" in risk_assessment:
            data = risk_assessment.get("data", {})
        else:
            data = risk_assessment

        approved = data.get("approved", False)
        shares = data.get("shares", 0)
        stop_loss = data.get("stop_loss", 0)
        profile = data.get("risk_profile", "neutral")

        return f"""
Profile: {profile}
Approved: {"Yes" if approved else "No"}
Recommended Shares: {shares}
Stop Loss: ${stop_loss:.2f}
"""

    def _parse_proposal(
        self,
        symbol: str,
        text: str,
        analysis_data: Dict,
    ) -> TradingProposal:
        """Parse trading proposal from LLM response."""
        import re

        def extract_field(pattern: str, default: Any) -> Any:
            match = re.search(pattern, text, re.IGNORECASE)
            return match.group(1).strip() if match else default

        def extract_price(pattern: str, default: float) -> float:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                price_str = match.group(1).replace("$", "").replace(",", "")
                try:
                    return float(price_str)
                except ValueError:
                    return default
            return default

        def extract_int(pattern: str, default: int) -> int:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return int(match.group(1).replace(",", ""))
                except ValueError:
                    return default
            return default

        # Get risk data for defaults
        risk_data = analysis_data.get("risk_assessment", {})
        if isinstance(risk_data, dict) and "data" in risk_data:
            risk_data = risk_data.get("data", {})

        action = extract_field(r"ACTION:\s*(\w+)", "HOLD")
        entry_price = extract_price(r"ENTRY_PRICE:\s*\$?([\d.,]+)", 0)
        shares = extract_int(r"SHARES:\s*([\d,]+)", risk_data.get("shares", 0))
        stop_loss = extract_price(r"STOP_LOSS:\s*\$?([\d.,]+)", risk_data.get("stop_loss", 0))
        target_price = extract_price(r"TARGET_PRICE:\s*\$?([\d.,]+)", 0)
        timeframe = extract_field(r"TIMEFRAME:\s*([^\n]+)", "2-4 weeks")
        conviction = extract_field(r"CONVICTION:\s*(\w+)", "MEDIUM")
        rationale = extract_field(r"RATIONALE:\s*([^\n]+(?:\n(?!ACTION|SYMBOL|ENTRY)[^\n]+)*)", "Based on analysis.")

        # Calculate risk/reward
        risk_reward = 0
        if entry_price > 0 and stop_loss > 0 and target_price > 0:
            risk = entry_price - stop_loss
            reward = target_price - entry_price
            if risk > 0:
                risk_reward = reward / risk

        return TradingProposal(
            action=action.upper(),
            symbol=symbol,
            entry_price=entry_price,
            shares=shares,
            stop_loss=stop_loss,
            target_price=target_price,
            timeframe=timeframe,
            conviction=conviction.upper(),
            rationale=rationale,
            risk_reward_ratio=round(risk_reward, 2),
        )
