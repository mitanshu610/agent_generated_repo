# =============================================================================
# agents/risk_team/neutral_profile.py
# =============================================================================
"""
Neutral Risk Profile Agent.

Balanced risk approach with moderate position sizes and stops.
"""
from typing import Any, Dict, List, Optional

from agents.base import RiskAgent, AgentOutput, AgentSignal
from config.logging import get_logger


logger = get_logger(__name__)


RISK_PARAMS = {
    "max_position_size": 0.08,    # 8% max per position
    "max_portfolio_risk": 0.15,   # 15% max total risk
    "stop_loss_percent": 0.12,    # 12% stop loss
    "atr_multiplier": 2.0,        # 2x ATR for stops
    "sector_limit": 0.30,         # 30% max sector exposure
}


class NeutralRiskProfile(RiskAgent):
    """
    Neutral risk profile with balanced approach.

    Characteristics:
    - 8% max position size
    - 12% stop loss
    - 2x ATR stops
    - Moderate sector concentration
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="neutral_risk",
            risk_profile="neutral",
            model_provider=model_provider,
            model_name=model_name,
        )
        self.params = RISK_PARAMS

    def get_system_prompt(self) -> str:
        return f"""You are a Neutral Risk Manager.

Your risk parameters:
- Max position size: {self.params['max_position_size']*100}%
- Stop loss: {self.params['stop_loss_percent']*100}%
- ATR multiplier: {self.params['atr_multiplier']}x
- Max sector exposure: {self.params['sector_limit']*100}%

You balance growth potential with capital preservation.
You use data-driven decisions without emotional bias.
"""

    def get_tools(self) -> list:
        from agents.risk_team.tools.risk_tools import get_risk_tools
        return get_risk_tools()

    async def assess_risk(
        self,
        symbol: str,
        proposal: Dict[str, Any],
        portfolio: Dict[str, Any],
    ) -> AgentOutput:
        """Assess risk from neutral perspective."""
        from agents.risk_team.tools.risk_tools import (
            calculate_position_size,
            calculate_stop_loss,
        )

        portfolio_value = portfolio.get("value", 100000)
        entry_price = proposal.get("entry_price", 0)

        # Calculate stop loss
        stop_result = await calculate_stop_loss.ainvoke({
            "symbol": symbol,
            "entry_price": entry_price,
            "atr_multiplier": self.params["atr_multiplier"],
        })

        stop_loss = stop_result.get("stop_loss", entry_price * 0.88)

        # Calculate position size with moderate risk
        position_result = await calculate_position_size.ainvoke({
            "symbol": symbol,
            "portfolio_value": portfolio_value,
            "risk_percent": 0.02,  # 2% risk per trade for neutral
            "entry_price": entry_price,
            "stop_loss_price": stop_loss,
        })

        shares = position_result.get("shares", 0)
        position_percent = position_result.get("position_percent", 0)

        # Cap at max position size
        if position_percent > self.params["max_position_size"] * 100:
            max_value = portfolio_value * self.params["max_position_size"]
            shares = int(max_value / entry_price)
            position_percent = self.params["max_position_size"] * 100

        # Risk assessment based on signal strength
        signal = proposal.get("signal", AgentSignal.HOLD)
        confidence = proposal.get("confidence", 0.5)
        approved = True
        notes = []

        if signal == AgentSignal.STRONG_BUY and confidence > 0.6:
            notes.append("Strong bullish signal with high confidence - full position")
        elif signal == AgentSignal.BUY:
            notes.append("Bullish signal - standard position")
        elif signal == AgentSignal.HOLD:
            notes.append("Neutral signal - half position if taking trade")
            shares = int(shares * 0.5)
        elif signal == AgentSignal.SELL:
            notes.append("Bearish signal - trade not recommended")
            approved = False
        elif signal == AgentSignal.STRONG_SELL:
            notes.append("Strong bearish signal - avoid trade")
            approved = False

        # Additional checks
        stop_distance = stop_result.get("stop_distance_percent", 0)
        if stop_distance > 15:
            notes.append("Wide stop - consider reducing position")
            shares = int(shares * 0.75)

        return AgentOutput(
            agent_name=self.full_name,
            role=self.role,
            signal=signal if approved else AgentSignal.HOLD,
            confidence=0.7 if approved else 0.4,
            analysis=f"""
Neutral Risk Assessment for {symbol}:

Position Sizing:
- Recommended shares: {shares}
- Position size: {position_percent:.1f}% of portfolio
- Entry price: ${entry_price:.2f}
- Stop loss: ${stop_loss:.2f} ({stop_distance:.1f}% below entry)

Risk Parameters:
- Max position: {self.params['max_position_size']*100}%
- Risk per trade: 2%
- ATR multiplier: {self.params['atr_multiplier']}x

Assessment: {"APPROVED" if approved else "NOT APPROVED"}
Notes: {'; '.join(notes)}
""",
            reasoning="Balanced risk assessment weighing growth and preservation.",
            data={
                "approved": approved,
                "shares": shares,
                "stop_loss": stop_loss,
                "position_percent": position_percent,
                "risk_profile": "neutral",
            },
        )
