# =============================================================================
# agents/analyst_team/tools/news_tools.py
# =============================================================================
"""
Tools for news analysis.
"""
from typing import Any, Dict, List

from langchain_core.tools import tool
from pydantic import BaseModel, Field


# =============================================================================
# Tool Input Schemas
# =============================================================================

class NewsInput(BaseModel):
    """Input for news retrieval."""
    symbol: str = Field(description="Stock ticker symbol (e.g., AAPL)")
    limit: int = Field(default=20, description="Maximum number of articles to retrieve")


class NewsAnalysisInput(BaseModel):
    """Input for news analysis."""
    symbol: str = Field(description="Stock ticker symbol")


# =============================================================================
# Tools
# =============================================================================

@tool(args_schema=NewsInput)
async def get_recent_news(symbol: str, limit: int = 20) -> Dict[str, Any]:
    """
    Get recent news articles for a stock.

    Returns headlines and sources from major financial news outlets.
    Use this to understand recent news flow and potential catalysts.
    """
    from data_sources.news.finnhub import FinnhubDataSource

    source = FinnhubDataSource()
    await source.initialize()

    news = await source.get_news(symbol, limit=limit)

    # Format for LLM consumption
    formatted = []
    for article in news[:limit]:
        formatted.append({
            "title": article.data.get("title"),
            "publisher": article.data.get("publisher"),
            "link": article.data.get("link"),
            "timestamp": article.timestamp,
        })

    return {
        "symbol": symbol,
        "article_count": len(formatted),
        "articles": formatted,
    }


@tool(args_schema=NewsAnalysisInput)
async def analyze_news_impact(symbol: str) -> Dict[str, Any]:
    """
    Analyze the potential impact of recent news on stock price.

    Categorizes news by type (earnings, product, regulatory, etc.)
    and assesses likely price impact direction.
    """
    from data_sources.news.finnhub import FinnhubDataSource

    source = FinnhubDataSource()
    await source.initialize()

    news = await source.get_news(symbol, limit=30)

    if not news:
        return {
            "symbol": symbol,
            "impact_assessment": "neutral",
            "reason": "no_recent_news",
        }

    # Categorize news by keywords
    categories = {
        "earnings": ["earnings", "revenue", "profit", "EPS", "quarterly"],
        "product": ["launch", "product", "release", "new", "innovation"],
        "regulatory": ["SEC", "FDA", "regulatory", "lawsuit", "investigation"],
        "analyst": ["upgrade", "downgrade", "target", "rating", "analyst"],
        "management": ["CEO", "CFO", "executive", "resign", "hire", "appoint"],
        "market": ["market", "sector", "industry", "competition"],
    }

    categorized = {cat: [] for cat in categories}
    uncategorized = []

    for article in news:
        title = article.data.get("title", "").lower()
        matched = False

        for category, keywords in categories.items():
            if any(kw.lower() in title for kw in keywords):
                categorized[category].append(article.data.get("title"))
                matched = True
                break

        if not matched:
            uncategorized.append(article.data.get("title"))

    # Simple impact assessment based on category mix
    impact_score = 0

    # Earnings news is high impact
    if categorized["earnings"]:
        impact_score += 2

    # Regulatory news is high impact
    if categorized["regulatory"]:
        impact_score += 2

    # Analyst news is medium impact
    if categorized["analyst"]:
        impact_score += 1

    # Management changes are medium impact
    if categorized["management"]:
        impact_score += 1

    impact_level = "high" if impact_score >= 3 else "medium" if impact_score >= 1 else "low"

    return {
        "symbol": symbol,
        "impact_level": impact_level,
        "news_breakdown": {cat: len(articles) for cat, articles in categorized.items()},
        "sample_headlines": {
            cat: articles[:3] for cat, articles in categorized.items() if articles
        },
        "total_articles": len(news),
    }


@tool(args_schema=NewsAnalysisInput)
async def get_macro_context(symbol: str) -> Dict[str, Any]:
    """
    Get broader macro-economic context relevant to the stock.

    Provides sector/industry context and major market themes
    that may affect the stock.
    """
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource

    source = YahooFundamentalsDataSource()
    await source.initialize()

    metrics = await source.get_key_metrics(symbol)

    sector = metrics.get("sector", "Unknown")
    industry = metrics.get("industry", "Unknown")

    # Sector-specific considerations
    sector_themes = {
        "Technology": [
            "AI/ML adoption trends",
            "Cloud computing growth",
            "Semiconductor supply chain",
            "Interest rate sensitivity",
        ],
        "Financial Services": [
            "Interest rate environment",
            "Credit quality trends",
            "Regulatory changes",
            "Fintech competition",
        ],
        "Healthcare": [
            "Drug pricing pressure",
            "FDA approval pipeline",
            "Patent expirations",
            "Demographic trends",
        ],
        "Consumer Cyclical": [
            "Consumer spending trends",
            "E-commerce vs retail",
            "Inflation impact",
            "Employment data",
        ],
        "Energy": [
            "Oil price movements",
            "Renewable energy transition",
            "Geopolitical risks",
            "Regulatory environment",
        ],
        "Real Estate": [
            "Interest rate sensitivity",
            "Occupancy trends",
            "Commercial vs residential",
            "Remote work impact",
        ],
    }

    themes = sector_themes.get(sector, [
        "General economic conditions",
        "Industry-specific factors",
        "Competitive dynamics",
    ])

    return {
        "symbol": symbol,
        "sector": sector,
        "industry": industry,
        "relevant_themes": themes,
        "macro_factors": [
            "Federal Reserve policy",
            "Inflation trends",
            "GDP growth",
            "Employment data",
        ],
        "note": "Consider these factors in context of current market conditions",
    }


@tool(args_schema=NewsAnalysisInput)
async def get_earnings_calendar(symbol: str) -> Dict[str, Any]:
    """
    Get upcoming earnings and important dates for a stock.

    Returns information about upcoming earnings dates and
    other significant corporate events.
    """
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource
    import time

    source = YahooFundamentalsDataSource()
    await source.initialize()

    metrics = await source.get_key_metrics(symbol)

    # Get analyst expectations
    target_high = metrics.get("target_high_price")
    target_low = metrics.get("target_low_price")
    target_mean = metrics.get("target_mean_price")
    num_analysts = metrics.get("number_of_analyst_opinions")
    recommendation = metrics.get("recommendation_mean")

    # Recommendation scale: 1 = Strong Buy, 5 = Strong Sell
    rec_text = "unknown"
    if recommendation:
        if recommendation <= 1.5:
            rec_text = "strong_buy"
        elif recommendation <= 2.5:
            rec_text = "buy"
        elif recommendation <= 3.5:
            rec_text = "hold"
        elif recommendation <= 4.5:
            rec_text = "sell"
        else:
            rec_text = "strong_sell"

    return {
        "symbol": symbol,
        "analyst_coverage": {
            "num_analysts": num_analysts,
            "consensus_recommendation": rec_text,
            "recommendation_score": recommendation,
            "price_targets": {
                "high": target_high,
                "mean": target_mean,
                "low": target_low,
            },
        },
        "note": "Earnings date information may require additional data source",
    }


# =============================================================================
# Tool Registry
# =============================================================================

def get_news_tools() -> list:
    """Get all news analysis tools."""
    return [
        get_recent_news,
        analyze_news_impact,
        get_macro_context,
        get_earnings_calendar,
    ]
