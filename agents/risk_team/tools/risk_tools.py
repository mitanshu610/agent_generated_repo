# =============================================================================
# agents/risk_team/tools/risk_tools.py
# =============================================================================
"""
Tools for risk assessment.
"""
from typing import Any, Dict

from langchain_core.tools import tool
from pydantic import BaseModel, Field


class PositionSizeInput(BaseModel):
    """Input for position sizing."""
    symbol: str = Field(description="Stock ticker symbol")
    portfolio_value: float = Field(description="Total portfolio value")
    risk_percent: float = Field(default=0.02, description="Max risk per trade (0.02 = 2%)")
    entry_price: float = Field(description="Planned entry price")
    stop_loss_price: float = Field(description="Stop loss price")


class StopLossInput(BaseModel):
    """Input for stop loss calculation."""
    symbol: str = Field(description="Stock ticker symbol")
    entry_price: float = Field(description="Entry price")
    atr_multiplier: float = Field(default=2.0, description="ATR multiplier for stop")


class PortfolioRiskInput(BaseModel):
    """Input for portfolio risk check."""
    symbol: str = Field(description="Stock to add")
    proposed_allocation: float = Field(description="Proposed allocation (0.1 = 10%)")
    current_positions: Dict[str, float] = Field(description="Current positions {symbol: allocation}")


@tool(args_schema=PositionSizeInput)
async def calculate_position_size(
    symbol: str,
    portfolio_value: float,
    risk_percent: float,
    entry_price: float,
    stop_loss_price: float,
) -> Dict[str, Any]:
    """
    Calculate optimal position size based on risk parameters.

    Uses the risk-based position sizing formula:
    Position Size = (Portfolio Value * Risk %) / (Entry - Stop Loss)
    """
    if entry_price <= stop_loss_price:
        return {
            "symbol": symbol,
            "error": "Entry price must be above stop loss for long positions",
        }

    risk_per_share = entry_price - stop_loss_price
    risk_amount = portfolio_value * risk_percent
    shares = int(risk_amount / risk_per_share)
    position_value = shares * entry_price
    position_percent = position_value / portfolio_value

    return {
        "symbol": symbol,
        "shares": shares,
        "position_value": round(position_value, 2),
        "position_percent": round(position_percent * 100, 2),
        "risk_per_share": round(risk_per_share, 2),
        "total_risk_amount": round(risk_amount, 2),
        "risk_percent": round(risk_percent * 100, 2),
        "entry_price": entry_price,
        "stop_loss_price": stop_loss_price,
    }


@tool(args_schema=StopLossInput)
async def calculate_stop_loss(
    symbol: str,
    entry_price: float,
    atr_multiplier: float = 2.0,
) -> Dict[str, Any]:
    """
    Calculate stop loss levels based on ATR (Average True Range).

    ATR-based stops adapt to the stock's volatility.
    """
    from data_sources.market.yahoo_finance import YahooFinanceDataSource
    import numpy as np

    source = YahooFinanceDataSource()
    await source.initialize()

    prices = await source.get_historical_prices(symbol, period="1mo", interval="1d")

    if len(prices) < 14:
        return {
            "symbol": symbol,
            "error": "Insufficient data for ATR calculation",
        }

    highs = np.array([p.data["high"] for p in prices])
    lows = np.array([p.data["low"] for p in prices])
    closes = np.array([p.data["close"] for p in prices])

    # Calculate True Range
    tr = []
    for i in range(1, len(prices)):
        tr1 = highs[i] - lows[i]
        tr2 = abs(highs[i] - closes[i-1])
        tr3 = abs(lows[i] - closes[i-1])
        tr.append(max(tr1, tr2, tr3))

    # ATR is average of last 14 true ranges
    atr = np.mean(tr[-14:])

    stop_loss = entry_price - (atr * atr_multiplier)
    stop_distance_percent = ((entry_price - stop_loss) / entry_price) * 100

    return {
        "symbol": symbol,
        "entry_price": entry_price,
        "atr_14": round(atr, 2),
        "atr_multiplier": atr_multiplier,
        "stop_loss": round(stop_loss, 2),
        "stop_distance": round(entry_price - stop_loss, 2),
        "stop_distance_percent": round(stop_distance_percent, 2),
        "alternative_stops": {
            "tight_1x_atr": round(entry_price - atr, 2),
            "normal_2x_atr": round(entry_price - atr * 2, 2),
            "wide_3x_atr": round(entry_price - atr * 3, 2),
        },
    }


@tool(args_schema=PortfolioRiskInput)
async def check_portfolio_risk(
    symbol: str,
    proposed_allocation: float,
    current_positions: Dict[str, float],
) -> Dict[str, Any]:
    """
    Check if a proposed position fits within portfolio risk limits.

    Analyzes concentration risk and correlation with existing positions.
    """
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource

    source = YahooFundamentalsDataSource()
    await source.initialize()

    # Get sector for proposed position
    metrics = await source.get_key_metrics(symbol)
    proposed_sector = metrics.get("sector", "Unknown")

    # Calculate current sector exposures
    sector_exposure = {}
    total_allocation = sum(current_positions.values())

    for pos_symbol, allocation in current_positions.items():
        pos_metrics = await source.get_key_metrics(pos_symbol)
        sector = pos_metrics.get("sector", "Unknown")
        sector_exposure[sector] = sector_exposure.get(sector, 0) + allocation

    # Check concentration limits
    new_total = total_allocation + proposed_allocation
    new_sector_exposure = sector_exposure.get(proposed_sector, 0) + proposed_allocation

    warnings = []
    approved = True

    # Single position limit (typically 10-20%)
    if proposed_allocation > 0.15:
        warnings.append(f"Position size {proposed_allocation*100:.1f}% exceeds 15% single position limit")
        approved = False

    # Sector concentration limit (typically 25-30%)
    if new_sector_exposure > 0.30:
        warnings.append(f"Sector exposure {new_sector_exposure*100:.1f}% would exceed 30% limit")

    # Total allocation check
    if new_total > 1.0:
        warnings.append(f"Total allocation {new_total*100:.1f}% would exceed 100%")
        approved = False

    return {
        "symbol": symbol,
        "proposed_allocation": round(proposed_allocation * 100, 2),
        "sector": proposed_sector,
        "current_sector_exposure": round(sector_exposure.get(proposed_sector, 0) * 100, 2),
        "new_sector_exposure": round(new_sector_exposure * 100, 2),
        "current_total_allocation": round(total_allocation * 100, 2),
        "new_total_allocation": round(new_total * 100, 2),
        "warnings": warnings,
        "approved": approved,
    }


def get_risk_tools() -> list:
    """Get all risk assessment tools."""
    return [
        calculate_position_size,
        calculate_stop_loss,
        check_portfolio_risk,
    ]
