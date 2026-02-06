# =============================================================================
# agents/analyst_team/tools/technical_tools.py
# =============================================================================
"""
Tools for technical analysis.
"""
from typing import Any, Dict, List

from langchain_core.tools import tool
from pydantic import BaseModel, Field


# =============================================================================
# Tool Input Schemas
# =============================================================================

class TechnicalInput(BaseModel):
    """Input for technical analysis."""
    symbol: str = Field(description="Stock ticker symbol (e.g., AAPL)")


class IndicatorsInput(BaseModel):
    """Input for technical indicators."""
    symbol: str = Field(description="Stock ticker symbol")
    period: str = Field(default="3mo", description="Time period for analysis")


# =============================================================================
# Tools
# =============================================================================

@tool(args_schema=IndicatorsInput)
async def calculate_technical_indicators(
    symbol: str,
    period: str = "3mo",
) -> Dict[str, Any]:
    """
    Calculate key technical indicators for a stock.

    Returns moving averages, RSI, MACD, and Bollinger Bands.
    Use this for technical analysis and identifying entry/exit points.
    """
    from data_sources.market.yahoo_finance import YahooFinanceDataSource
    import numpy as np

    source = YahooFinanceDataSource()
    await source.initialize()

    prices = await source.get_historical_prices(symbol, period=period, interval="1d")

    if len(prices) < 20:
        return {
            "symbol": symbol,
            "error": "Insufficient data for technical analysis",
            "data_points": len(prices),
        }

    closes = np.array([p.data["close"] for p in prices])
    highs = np.array([p.data["high"] for p in prices])
    lows = np.array([p.data["low"] for p in prices])

    # Current price
    current = closes[-1]

    # Simple Moving Averages
    sma_10 = np.mean(closes[-10:]) if len(closes) >= 10 else None
    sma_20 = np.mean(closes[-20:]) if len(closes) >= 20 else None
    sma_50 = np.mean(closes[-50:]) if len(closes) >= 50 else None

    # Exponential Moving Average (12 and 26 for MACD)
    def ema(data, period):
        if len(data) < period:
            return None
        multiplier = 2 / (period + 1)
        ema_val = np.mean(data[:period])
        for price in data[period:]:
            ema_val = (price - ema_val) * multiplier + ema_val
        return ema_val

    ema_12 = ema(closes, 12)
    ema_26 = ema(closes, 26)

    # MACD
    macd = None
    macd_signal = None
    if ema_12 and ema_26:
        macd = ema_12 - ema_26
        # Signal line is 9-day EMA of MACD (simplified)
        macd_signal = macd * 0.8  # Approximation

    # RSI (14-day)
    def calculate_rsi(prices, period=14):
        if len(prices) < period + 1:
            return None
        deltas = np.diff(prices)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)

        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])

        if avg_loss == 0:
            return 100
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))

    rsi = calculate_rsi(closes)

    # Bollinger Bands (20-day, 2 std)
    bb_middle = sma_20
    bb_upper = None
    bb_lower = None
    if bb_middle and len(closes) >= 20:
        std = np.std(closes[-20:])
        bb_upper = bb_middle + (2 * std)
        bb_lower = bb_middle - (2 * std)

    # Trend assessment
    trend = "neutral"
    if sma_20 and sma_50:
        if current > sma_20 > sma_50:
            trend = "bullish"
        elif current < sma_20 < sma_50:
            trend = "bearish"

    # RSI interpretation
    rsi_signal = "neutral"
    if rsi:
        if rsi > 70:
            rsi_signal = "overbought"
        elif rsi < 30:
            rsi_signal = "oversold"

    return {
        "symbol": symbol,
        "current_price": round(current, 2),
        "moving_averages": {
            "sma_10": round(sma_10, 2) if sma_10 else None,
            "sma_20": round(sma_20, 2) if sma_20 else None,
            "sma_50": round(sma_50, 2) if sma_50 else None,
            "ema_12": round(ema_12, 2) if ema_12 else None,
            "ema_26": round(ema_26, 2) if ema_26 else None,
        },
        "macd": {
            "macd_line": round(macd, 4) if macd else None,
            "signal_line": round(macd_signal, 4) if macd_signal else None,
            "histogram": round(macd - macd_signal, 4) if macd and macd_signal else None,
        },
        "rsi": {
            "value": round(rsi, 2) if rsi else None,
            "signal": rsi_signal,
        },
        "bollinger_bands": {
            "upper": round(bb_upper, 2) if bb_upper else None,
            "middle": round(bb_middle, 2) if bb_middle else None,
            "lower": round(bb_lower, 2) if bb_lower else None,
        },
        "trend": trend,
        "data_points": len(prices),
    }


@tool(args_schema=TechnicalInput)
async def find_chart_patterns(symbol: str) -> Dict[str, Any]:
    """
    Identify potential chart patterns in price data.

    Looks for common patterns like double tops/bottoms, head and shoulders,
    triangles, and trend channels.
    """
    from data_sources.market.yahoo_finance import YahooFinanceDataSource
    import numpy as np

    source = YahooFinanceDataSource()
    await source.initialize()

    prices = await source.get_historical_prices(symbol, period="3mo", interval="1d")

    if len(prices) < 30:
        return {
            "symbol": symbol,
            "patterns": [],
            "error": "Insufficient data for pattern recognition",
        }

    closes = np.array([p.data["close"] for p in prices])
    highs = np.array([p.data["high"] for p in prices])
    lows = np.array([p.data["low"] for p in prices])

    patterns = []

    # Find local maxima and minima
    def find_peaks(data, order=5):
        peaks = []
        for i in range(order, len(data) - order):
            if data[i] == max(data[i-order:i+order+1]):
                peaks.append((i, data[i]))
        return peaks

    def find_troughs(data, order=5):
        troughs = []
        for i in range(order, len(data) - order):
            if data[i] == min(data[i-order:i+order+1]):
                troughs.append((i, data[i]))
        return troughs

    peaks = find_peaks(highs)
    troughs = find_troughs(lows)

    # Check for double top (two peaks at similar levels)
    if len(peaks) >= 2:
        recent_peaks = peaks[-2:]
        peak_diff = abs(recent_peaks[0][1] - recent_peaks[1][1]) / recent_peaks[0][1]
        if peak_diff < 0.03:  # Within 3%
            patterns.append({
                "type": "double_top",
                "description": "Potential double top pattern (bearish)",
                "resistance_level": round((recent_peaks[0][1] + recent_peaks[1][1]) / 2, 2),
            })

    # Check for double bottom (two troughs at similar levels)
    if len(troughs) >= 2:
        recent_troughs = troughs[-2:]
        trough_diff = abs(recent_troughs[0][1] - recent_troughs[1][1]) / recent_troughs[0][1]
        if trough_diff < 0.03:  # Within 3%
            patterns.append({
                "type": "double_bottom",
                "description": "Potential double bottom pattern (bullish)",
                "support_level": round((recent_troughs[0][1] + recent_troughs[1][1]) / 2, 2),
            })

    # Check for trend (using linear regression)
    x = np.arange(len(closes))
    slope = np.polyfit(x, closes, 1)[0]
    trend_strength = abs(slope) / np.mean(closes) * 100

    if slope > 0 and trend_strength > 0.1:
        patterns.append({
            "type": "uptrend",
            "description": f"Upward trend with {trend_strength:.2f}% daily gain",
            "strength": "strong" if trend_strength > 0.3 else "moderate",
        })
    elif slope < 0 and trend_strength > 0.1:
        patterns.append({
            "type": "downtrend",
            "description": f"Downward trend with {trend_strength:.2f}% daily decline",
            "strength": "strong" if trend_strength > 0.3 else "moderate",
        })
    else:
        patterns.append({
            "type": "sideways",
            "description": "Price moving sideways (consolidation)",
            "range": f"{round(min(lows), 2)} - {round(max(highs), 2)}",
        })

    return {
        "symbol": symbol,
        "patterns": patterns,
        "peaks_found": len(peaks),
        "troughs_found": len(troughs),
        "price_range": {
            "high": round(max(highs), 2),
            "low": round(min(lows), 2),
            "current": round(closes[-1], 2),
        },
    }


@tool(args_schema=TechnicalInput)
async def get_support_resistance_levels(symbol: str) -> Dict[str, Any]:
    """
    Calculate key support and resistance levels.

    Identifies price levels where the stock has historically
    found support or faced resistance.
    """
    from data_sources.market.yahoo_finance import YahooFinanceDataSource
    import numpy as np

    source = YahooFinanceDataSource()
    await source.initialize()

    prices = await source.get_historical_prices(symbol, period="6mo", interval="1d")

    if len(prices) < 30:
        return {
            "symbol": symbol,
            "error": "Insufficient data",
        }

    closes = np.array([p.data["close"] for p in prices])
    highs = np.array([p.data["high"] for p in prices])
    lows = np.array([p.data["low"] for p in prices])
    current = closes[-1]

    # Find key levels using price clustering
    all_prices = np.concatenate([closes, highs, lows])

    # Round to reduce noise
    rounded = np.round(all_prices, -1 if current > 100 else 0)

    # Find price levels that appear frequently
    unique, counts = np.unique(rounded, return_counts=True)
    freq_indices = np.argsort(counts)[-10:]  # Top 10 most frequent levels

    key_levels = sorted(unique[freq_indices])

    # Separate into support and resistance
    support_levels = [l for l in key_levels if l < current]
    resistance_levels = [l for l in key_levels if l > current]

    # Get nearest levels
    nearest_support = max(support_levels) if support_levels else None
    nearest_resistance = min(resistance_levels) if resistance_levels else None

    # Fibonacci levels from recent swing
    high_52w = max(highs)
    low_52w = min(lows)
    diff = high_52w - low_52w

    fib_levels = {
        "0%": round(low_52w, 2),
        "23.6%": round(low_52w + diff * 0.236, 2),
        "38.2%": round(low_52w + diff * 0.382, 2),
        "50%": round(low_52w + diff * 0.5, 2),
        "61.8%": round(low_52w + diff * 0.618, 2),
        "100%": round(high_52w, 2),
    }

    return {
        "symbol": symbol,
        "current_price": round(current, 2),
        "support_levels": [round(s, 2) for s in sorted(support_levels, reverse=True)[:3]],
        "resistance_levels": [round(r, 2) for r in sorted(resistance_levels)[:3]],
        "nearest_support": round(nearest_support, 2) if nearest_support else None,
        "nearest_resistance": round(nearest_resistance, 2) if nearest_resistance else None,
        "fibonacci_retracement": fib_levels,
        "52_week_range": {
            "high": round(high_52w, 2),
            "low": round(low_52w, 2),
        },
    }


@tool(args_schema=TechnicalInput)
async def get_volume_analysis(symbol: str) -> Dict[str, Any]:
    """
    Analyze volume patterns and trends.

    Examines volume relative to price movements to identify
    accumulation, distribution, or unusual activity.
    """
    from data_sources.market.yahoo_finance import YahooFinanceDataSource
    import numpy as np

    source = YahooFinanceDataSource()
    await source.initialize()

    prices = await source.get_historical_prices(symbol, period="3mo", interval="1d")

    if len(prices) < 20:
        return {
            "symbol": symbol,
            "error": "Insufficient data",
        }

    closes = np.array([p.data["close"] for p in prices])
    volumes = np.array([p.data["volume"] for p in prices])

    # Average volume
    avg_volume_20 = np.mean(volumes[-20:])
    avg_volume_50 = np.mean(volumes[-50:]) if len(volumes) >= 50 else None
    current_volume = volumes[-1]

    # Volume trend
    recent_avg = np.mean(volumes[-5:])
    older_avg = np.mean(volumes[-20:-5]) if len(volumes) >= 20 else None

    volume_trend = "stable"
    if older_avg:
        if recent_avg > older_avg * 1.3:
            volume_trend = "increasing"
        elif recent_avg < older_avg * 0.7:
            volume_trend = "decreasing"

    # Price-volume correlation (are price up days accompanied by volume?)
    price_changes = np.diff(closes)
    vol_on_up = np.mean(volumes[1:][price_changes > 0]) if any(price_changes > 0) else 0
    vol_on_down = np.mean(volumes[1:][price_changes < 0]) if any(price_changes < 0) else 0

    accumulation = vol_on_up > vol_on_down * 1.2
    distribution = vol_on_down > vol_on_up * 1.2

    pattern = "neutral"
    if accumulation:
        pattern = "accumulation"
    elif distribution:
        pattern = "distribution"

    # Unusual volume days
    high_vol_days = sum(1 for v in volumes[-20:] if v > avg_volume_20 * 2)

    return {
        "symbol": symbol,
        "current_volume": int(current_volume),
        "average_volume_20d": int(avg_volume_20),
        "average_volume_50d": int(avg_volume_50) if avg_volume_50 else None,
        "volume_ratio": round(current_volume / avg_volume_20, 2) if avg_volume_20 else None,
        "volume_trend": volume_trend,
        "volume_pattern": pattern,
        "high_volume_days_20d": high_vol_days,
        "interpretation": {
            "accumulation": "Institutional buying detected" if pattern == "accumulation" else None,
            "distribution": "Institutional selling detected" if pattern == "distribution" else None,
        },
    }


# =============================================================================
# Tool Registry
# =============================================================================

def get_technical_tools() -> list:
    """Get all technical analysis tools."""
    return [
        calculate_technical_indicators,
        find_chart_patterns,
        get_support_resistance_levels,
        get_volume_analysis,
    ]
