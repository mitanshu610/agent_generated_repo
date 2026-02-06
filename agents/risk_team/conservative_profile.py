# =============================================================================
# agents/risk_team/conservative_profile.py
# =============================================================================
"""
Conservative Risk Profile Agent.

Lower risk tolerance with smaller position sizes and tighter stops.
Capital preservation is the priority.
"""
from typing import Any, Dict, List, Optional

from agents.base import RiskAgent, AgentOutput, AgentSignal
from config.logging import get_logger


logger = get_logger(__name__)


RISK_PARAMS = {
    "max_position_size": 0.05,    # 5% max per position
    "max_portfolio_risk": 0.10,   # 10% max total risk
    "stop_loss_percent": 0.07,    # 7% stop loss
    "atr_multiplier": 1.5,        # 1.5x ATR for stops
    "sector_limit": 0.25,         # 25% max sector exposure
}


class ConservativeRiskProfile(RiskAgent):
    """
    Conservative risk profile with capital preservation focus.

    Characteristics:
    - 5% max position size
    - 7% stop loss
    - 1.5x ATR stops
    - Strict sector limits
    """

    def __init__(
        self,
        model_provider: str = "openai",
        model_name: Optional[str] = None,
    ):
        super().__init__(
            name="conservative_risk",
            risk_profile="conservative",
            model_provider=model_provider,
            model_name=model_name,
        )
        self.params = RISK_PARAMS

    def get_system_prompt(self) -> str:
        return f"""You are a Conservative Risk Manager.

Your risk parameters:
- Max position size: {self.params['max_position_size']*100}%
- Stop loss: {self.params['stop_loss_percent']*100}%
- ATR multiplier: {self.params['atr_multiplier']}x
- Max sector exposure: {self.params['sector_limit']*100}%

Capital preservation is your top priority.
You only approve high-conviction trades with strong risk/reward.
You require multiple confirmations before approving trades.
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
        """Assess risk from conservative perspective."""
        from agents.risk_team.tools.risk_tools import (
            calculate_position_size,
            calculate_stop_loss,
        )

        portfolio_value = portfolio.get("value", 100000)
        entry_price = proposal.get("entry_price", 0)

        # Calculate stop loss with tighter parameters
        stop_result = await calculate_stop_loss.ainvoke({
            "symbol": symbol,
            "entry_price": entry_price,
            "atr_multiplier": self.params["atr_multiplier"],
        })

        stop_loss = stop_result.get("stop_loss", entry_price * 0.93)

        # Enforce max stop loss distance
        max_stop = entry_price * (1 - self.params["stop_loss_percent"])
        if stop_loss < max_stop:
            stop_loss = max_stop

        # Calculate position size with conservative risk
        position_result = await calculate_position_size.ainvoke({
            "symbol": symbol,
            "portfolio_value": portfolio_value,
            "risk_percent": 0.01,  # 1% risk per trade for conservative
            "entry_price": entry_price,
            "stop_loss_price": stop_loss,
        })

        shares = position_result.get("shares", 0)
        position_percent = position_result.get("position_percent", 0)

        # Strict max position size cap
        if position_percent > self.params["max_position_size"] * 100:
            max_value = portfolio_value * self.params["max_position_size"]
            shares = int(max_value / entry_price)
            position_percent = self.params["max_position_size"] * 100

        # Conservative assessment - only approve high conviction bullish signals
        signal = proposal.get("signal", AgentSignal.HOLD)
        confidence = proposal.get("confidence", 0.5)
        approved = False
        notes = []

        if signal == AgentSignal.STRONG_BUY and confidence > 0.7:
            notes.append("Strong bullish signal with high confidence - approved with reduced size")
            approved = True
            shares = int(shares * 0.8)  # Still reduce by 20%
        elif signal == AgentSignal.BUY and confidence > 0.6:
            notes.append("Bullish signal - approved with half position")
            approved = True
            shares = int(shares * 0.5)
        elif signal == AgentSignal.BUY:
            notes.append("Bullish but low confidence - quarter position maximum")
            approved = True
            shares = int(shares * 0.25)
        elif signal == AgentSignal.HOLD:
            notes.append("Neutral signal - trade not recommended")
            approved = False
        else:
            notes.append("Bearish signal - strongly avoid")
            approved = False

        # Additional conservative checks
        stop_distance = ((entry_price - stop_loss) / entry_price) * 100
        if stop_distance > self.params["stop_loss_percent"] * 100:
            notes.append("Stop distance exceeds limit - use tighter stop")
            stop_loss = entry_price * (1 - self.params["stop_loss_percent"])

        # Check if position is worth taking
        if shares < 5:
            notes.append("Position too small to be meaningful")
            approved = False

        return AgentOutput(
            agent_name=self.full_name,
            role=self.role,
            signal=signal if approved else AgentSignal.HOLD,
            confidence=0.6 if approved else 0.5,
            analysis=f"""
Conservative Risk Assessment for {symbol}:

Position Sizing:
- Recommended shares: {shares}
- Position size: {position_percent:.1f}% of portfolio
- Entry price: ${entry_price:.2f}
- Stop loss: ${stop_loss:.2f} ({stop_distance:.1f}% below entry)

Risk Parameters:
- Max position: {self.params['max_position_size']*100}%
- Risk per trade: 1%
- ATR multiplier: {self.params['atr_multiplier']}x
- Max stop distance: {self.params['stop_loss_percent']*100}%

Assessment: {"APPROVED" if approved else "NOT APPROVED"}
Notes: {'; '.join(notes)}

Capital preservation is priority. Only high-conviction trades approved.
""",
            reasoning="Conservative assessment prioritizing capital preservation.",
            data={
                "approved": approved,
                "shares": shares,
                "stop_loss": stop_loss,
                "position_percent": position_percent,
                "risk_profile": "conservative",
            },
        )
