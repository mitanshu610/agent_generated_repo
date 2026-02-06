# =============================================================================
# agents/risk_team/aggressive_profile.py
# =============================================================================
"""
Aggressive Risk Profile Agent.

Higher risk tolerance with larger position sizes and wider stops.
"""
from typing import Any, Dict, List, Optional

from agents.base import RiskAgent, AgentOutput, AgentSignal
from config.logging import get_logger


logger = get_logger(__name__)


RISK_PARAMS = {
    "max_position_size": 0.15,    # 15% max per position
    "max_portfolio_risk": 0.25,   # 25% max total risk
    "stop_loss_percent": 0.20,    # 20% stop loss
    "atr_multiplier": 3.0,        # 3x ATR for stops
    "sector_limit": 0.40,         # 40% max sector exposure
}


class AggressiveRiskProfile(RiskAgent):
    """
    Aggressive risk profile with higher risk tolerance.

    Characteristics:
    - 15% max position size
    - 20% stop loss
    - 3x ATR stops
    - Higher sector concentration allowed
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="aggressive_risk",
            risk_profile="aggressive",
            model_provider=model_provider,
            model_name=model_name,
        )
        self.params = RISK_PARAMS

    def get_system_prompt(self) -> str:
        return f"""You are an Aggressive Risk Manager.

Your risk parameters:
- Max position size: {self.params['max_position_size']*100}%
- Stop loss: {self.params['stop_loss_percent']*100}%
- ATR multiplier: {self.params['atr_multiplier']}x
- Max sector exposure: {self.params['sector_limit']*100}%

You favor growth and momentum over capital preservation.
You're comfortable with higher volatility for potentially higher returns.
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
        """Assess risk from aggressive perspective."""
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

        stop_loss = stop_result.get("stop_loss", entry_price * 0.80)

        # Calculate position size
        position_result = await calculate_position_size.ainvoke({
            "symbol": symbol,
            "portfolio_value": portfolio_value,
            "risk_percent": 0.03,  # 3% risk per trade for aggressive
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

        # Risk assessment
        signal = proposal.get("signal", AgentSignal.HOLD)
        approved = True
        notes = []

        # Aggressive profile approves most trades if signal is bullish
        if signal in (AgentSignal.STRONG_BUY, AgentSignal.BUY):
            notes.append("Bullish signal - approved for aggressive position")
        elif signal == AgentSignal.HOLD:
            notes.append("Neutral signal - reduced position recommended")
            shares = int(shares * 0.5)
        else:
            notes.append("Bearish signal - consider short or skip")
            approved = False

        return AgentOutput(
            agent_name=self.full_name,
            role=self.role,
            signal=signal if approved else AgentSignal.HOLD,
            confidence=0.8 if approved else 0.3,
            analysis=f"""
Aggressive Risk Assessment for {symbol}:

Position Sizing:
- Recommended shares: {shares}
- Position size: {position_percent:.1f}% of portfolio
- Entry price: ${entry_price:.2f}
- Stop loss: ${stop_loss:.2f} ({stop_result.get('stop_distance_percent', 0):.1f}% below entry)

Risk Parameters:
- Max position: {self.params['max_position_size']*100}%
- Risk per trade: 3%
- ATR multiplier: {self.params['atr_multiplier']}x

Assessment: {"APPROVED" if approved else "NOT APPROVED"}
Notes: {'; '.join(notes)}
""",
            reasoning="Aggressive risk assessment favoring growth over capital preservation.",
            data={
                "approved": approved,
                "shares": shares,
                "stop_loss": stop_loss,
                "position_percent": position_percent,
                "risk_profile": "aggressive",
            },
        )
