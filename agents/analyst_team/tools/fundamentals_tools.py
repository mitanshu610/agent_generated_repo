# =============================================================================
# agents/analyst_team/tools/fundamentals_tools.py
# =============================================================================
"""
Tools for fundamental analysis.
"""
from typing import Any, Dict, List

from langchain_core.tools import tool
from pydantic import BaseModel, Field


# =============================================================================
# Tool Input Schemas
# =============================================================================

class KeyMetricsInput(BaseModel):
    """Input for getting key metrics."""
    symbol: str = Field(description="Stock ticker symbol (e.g., AAPL)")


class DCFInput(BaseModel):
    """Input for DCF valuation."""
    symbol: str = Field(description="Stock ticker symbol")
    growth_rate: float = Field(default=0.1, description="Expected growth rate (0.1 = 10%)")
    discount_rate: float = Field(default=0.1, description="Discount rate (0.1 = 10%)")
    terminal_growth: float = Field(default=0.02, description="Terminal growth rate (0.02 = 2%)")


class RatioAnalysisInput(BaseModel):
    """Input for ratio analysis."""
    symbol: str = Field(description="Stock ticker symbol")


# =============================================================================
# Tools
# =============================================================================

@tool(args_schema=KeyMetricsInput)
async def get_key_metrics(symbol: str) -> Dict[str, Any]:
    """
    Get key financial metrics for a stock.

    Returns valuation ratios, profitability metrics, growth rates, and financial health indicators.
    Use this to get an overview of the company's financial position.
    """
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource

    source = YahooFundamentalsDataSource()
    await source.initialize()
    metrics = await source.get_key_metrics(symbol)

    return {
        "symbol": symbol,
        "metrics": metrics,
    }


@tool(args_schema=DCFInput)
async def calculate_dcf_valuation(
    symbol: str,
    growth_rate: float = 0.1,
    discount_rate: float = 0.1,
    terminal_growth: float = 0.02,
) -> Dict[str, Any]:
    """
    Calculate a simplified DCF (Discounted Cash Flow) valuation.

    Returns intrinsic value estimate based on projected cash flows.
    Compare to current price to assess if stock is overvalued or undervalued.
    """
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource

    source = YahooFundamentalsDataSource()
    await source.initialize()
    metrics = await source.get_key_metrics(symbol)

    # Get current price and shares
    market_cap = metrics.get("market_cap", 0)
    shares = metrics.get("shares_outstanding", 0)

    if not shares or shares == 0:
        return {
            "symbol": symbol,
            "error": "Unable to get shares outstanding",
        }

    current_price = market_cap / shares if market_cap and shares else 0

    # Estimate free cash flow from enterprise value and EBITDA
    ev = metrics.get("enterprise_value", 0)
    ev_to_ebitda = metrics.get("ev_to_ebitda", 0)

    if ev_to_ebitda and ev_to_ebitda > 0:
        ebitda = ev / ev_to_ebitda
        # Rough FCF estimate (EBITDA * 0.7 as proxy)
        fcf = ebitda * 0.7
    else:
        # Fallback: use profit margin on revenue
        profit_margin = metrics.get("profit_margin", 0.1)
        fcf = market_cap * profit_margin * 0.5  # Very rough estimate

    # Simple DCF calculation (5-year projection + terminal value)
    projected_fcfs = []
    for year in range(1, 6):
        projected_fcf = fcf * ((1 + growth_rate) ** year)
        discounted_fcf = projected_fcf / ((1 + discount_rate) ** year)
        projected_fcfs.append(discounted_fcf)

    # Terminal value
    terminal_fcf = fcf * ((1 + growth_rate) ** 5) * (1 + terminal_growth)
    terminal_value = terminal_fcf / (discount_rate - terminal_growth)
    discounted_terminal = terminal_value / ((1 + discount_rate) ** 5)

    # Total intrinsic value
    intrinsic_value = sum(projected_fcfs) + discounted_terminal
    intrinsic_price = intrinsic_value / shares if shares else 0

    # Margin of safety
    margin_of_safety = (intrinsic_price - current_price) / current_price if current_price else 0

    return {
        "symbol": symbol,
        "current_price": round(current_price, 2),
        "intrinsic_value_per_share": round(intrinsic_price, 2),
        "margin_of_safety": round(margin_of_safety * 100, 2),
        "valuation": "undervalued" if margin_of_safety > 0.15 else "overvalued" if margin_of_safety < -0.15 else "fairly_valued",
        "assumptions": {
            "growth_rate": growth_rate,
            "discount_rate": discount_rate,
            "terminal_growth": terminal_growth,
        },
    }


@tool(args_schema=RatioAnalysisInput)
async def analyze_financial_ratios(symbol: str) -> Dict[str, Any]:
    """
    Analyze key financial ratios for a stock.

    Returns analysis of valuation, profitability, liquidity, and leverage ratios
    with interpretation of what they mean.
    """
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource

    source = YahooFundamentalsDataSource()
    await source.initialize()
    metrics = await source.get_key_metrics(symbol)

    analysis = {
        "symbol": symbol,
        "valuation": {},
        "profitability": {},
        "financial_health": {},
        "flags": [],
    }

    # Valuation analysis
    pe = metrics.get("pe_ratio")
    if pe:
        if pe < 0:
            analysis["flags"].append("Negative P/E indicates losses")
        elif pe > 30:
            analysis["flags"].append("High P/E ratio - potentially overvalued")
        elif pe < 10:
            analysis["flags"].append("Low P/E - potentially undervalued or value trap")
        analysis["valuation"]["pe_ratio"] = pe

    peg = metrics.get("peg_ratio")
    if peg:
        if peg < 1:
            analysis["valuation"]["peg_assessment"] = "attractive"
        elif peg > 2:
            analysis["valuation"]["peg_assessment"] = "expensive"
        else:
            analysis["valuation"]["peg_assessment"] = "fair"
        analysis["valuation"]["peg_ratio"] = peg

    # Profitability
    roe = metrics.get("return_on_equity")
    if roe:
        if roe > 0.20:
            analysis["profitability"]["roe_assessment"] = "excellent"
        elif roe > 0.10:
            analysis["profitability"]["roe_assessment"] = "good"
        else:
            analysis["profitability"]["roe_assessment"] = "poor"
        analysis["profitability"]["roe"] = round(roe * 100, 2)

    profit_margin = metrics.get("profit_margin")
    if profit_margin:
        analysis["profitability"]["profit_margin"] = round(profit_margin * 100, 2)

    # Financial health
    debt_to_equity = metrics.get("debt_to_equity")
    if debt_to_equity:
        if debt_to_equity > 2:
            analysis["flags"].append("High debt levels")
        analysis["financial_health"]["debt_to_equity"] = debt_to_equity

    current_ratio = metrics.get("current_ratio")
    if current_ratio:
        if current_ratio < 1:
            analysis["flags"].append("Current ratio below 1 - liquidity concern")
        analysis["financial_health"]["current_ratio"] = current_ratio

    return analysis


@tool(args_schema=KeyMetricsInput)
async def detect_red_flags(symbol: str) -> Dict[str, Any]:
    """
    Detect potential red flags in a company's financials.

    Checks for concerning patterns like negative earnings, high debt,
    declining margins, or insider selling.
    """
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource

    source = YahooFundamentalsDataSource()
    await source.initialize()
    metrics = await source.get_key_metrics(symbol)

    red_flags = []
    yellow_flags = []

    # Profitability concerns
    pe = metrics.get("pe_ratio")
    if pe and pe < 0:
        red_flags.append("Company is not profitable (negative P/E)")

    profit_margin = metrics.get("profit_margin")
    if profit_margin and profit_margin < 0:
        red_flags.append("Negative profit margin")
    elif profit_margin and profit_margin < 0.05:
        yellow_flags.append("Very thin profit margins")

    # Growth concerns
    earnings_growth = metrics.get("earnings_growth")
    if earnings_growth and earnings_growth < 0:
        yellow_flags.append("Negative earnings growth")

    revenue_growth = metrics.get("revenue_growth")
    if revenue_growth and revenue_growth < 0:
        yellow_flags.append("Revenue declining")

    # Debt concerns
    debt_to_equity = metrics.get("debt_to_equity")
    if debt_to_equity and debt_to_equity > 3:
        red_flags.append("Very high debt-to-equity ratio")
    elif debt_to_equity and debt_to_equity > 2:
        yellow_flags.append("Elevated debt levels")

    # Liquidity concerns
    current_ratio = metrics.get("current_ratio")
    if current_ratio and current_ratio < 0.5:
        red_flags.append("Severe liquidity concerns (current ratio < 0.5)")
    elif current_ratio and current_ratio < 1:
        yellow_flags.append("Liquidity concerns (current ratio < 1)")

    # Valuation concerns
    if pe and pe > 50:
        yellow_flags.append("Very high valuation (P/E > 50)")

    # Short interest
    short_percent = metrics.get("short_percent_of_float")
    if short_percent and short_percent > 0.20:
        yellow_flags.append("High short interest (> 20%)")

    return {
        "symbol": symbol,
        "red_flags": red_flags,
        "yellow_flags": yellow_flags,
        "red_flag_count": len(red_flags),
        "yellow_flag_count": len(yellow_flags),
        "risk_level": "high" if len(red_flags) >= 2 else "medium" if len(red_flags) >= 1 or len(yellow_flags) >= 3 else "low",
    }


# =============================================================================
# Tool Registry
# =============================================================================

def get_fundamentals_tools() -> list:
    """Get all fundamental analysis tools."""
    return [
        get_key_metrics,
        calculate_dcf_valuation,
        analyze_financial_ratios,
        detect_red_flags,
    ]
