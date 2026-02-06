# =============================================================================
# agents/analyst_team/tools/sentiment_tools.py
# =============================================================================
"""
Tools for sentiment analysis.
"""
from typing import Any, Dict, List

from langchain_core.tools import tool
from pydantic import BaseModel, Field


# =============================================================================
# Tool Input Schemas
# =============================================================================

class SentimentInput(BaseModel):
    """Input for sentiment analysis."""
    symbol: str = Field(description="Stock ticker symbol (e.g., AAPL)")


class MentionsInput(BaseModel):
    """Input for getting social mentions."""
    symbol: str = Field(description="Stock ticker symbol")
    limit: int = Field(default=100, description="Maximum number of mentions to retrieve")


# =============================================================================
# Tools
# =============================================================================

@tool(args_schema=SentimentInput)
async def get_social_sentiment(symbol: str) -> Dict[str, Any]:
    """
    Get aggregated social media sentiment for a stock.

    Analyzes mentions from Reddit (wallstreetbets, stocks, investing, etc.)
    to determine overall sentiment and engagement levels.
    """
    from data_sources.social.reddit import RedditDataSource

    source = RedditDataSource()
    await source.initialize()

    if not source._is_initialized:
        return {
            "symbol": symbol,
            "error": "Reddit API not configured",
            "sentiment_score": 0,
            "total_mentions": 0,
        }

    sentiment = await source.get_sentiment_summary(symbol)
    return sentiment


@tool(args_schema=MentionsInput)
async def get_recent_mentions(symbol: str, limit: int = 100) -> Dict[str, Any]:
    """
    Get recent social media mentions for a stock.

    Returns individual posts mentioning the stock from Reddit,
    sorted by recency. Useful for understanding current discussions.
    """
    from data_sources.social.reddit import RedditDataSource

    source = RedditDataSource()
    await source.initialize()

    if not source._is_initialized:
        return {
            "symbol": symbol,
            "error": "Reddit API not configured",
            "mentions": [],
        }

    mentions = await source.get_mentions(symbol, limit=limit)

    # Format for LLM consumption
    formatted = []
    for m in mentions[:20]:  # Limit to 20 for context window
        formatted.append({
            "title": m.data.get("title"),
            "score": m.data.get("score"),
            "comments": m.data.get("comments"),
            "sentiment": m.data.get("sentiment"),
            "subreddit": m.metadata.get("subreddit"),
            "timestamp": m.timestamp,
        })

    return {
        "symbol": symbol,
        "total_found": len(mentions),
        "sample_size": len(formatted),
        "mentions": formatted,
    }


@tool(args_schema=SentimentInput)
async def analyze_sentiment_trend(symbol: str) -> Dict[str, Any]:
    """
    Analyze the trend of sentiment over recent mentions.

    Determines if sentiment is improving, declining, or stable
    based on temporal analysis of social media posts.
    """
    from data_sources.social.reddit import RedditDataSource
    import time

    source = RedditDataSource()
    await source.initialize()

    if not source._is_initialized:
        return {
            "symbol": symbol,
            "error": "Reddit API not configured",
            "trend": "unknown",
        }

    mentions = await source.get_mentions(symbol, limit=200)

    if len(mentions) < 10:
        return {
            "symbol": symbol,
            "trend": "insufficient_data",
            "mention_count": len(mentions),
        }

    # Split into recent vs older
    now = int(time.time())
    one_day_ago = now - 86400
    three_days_ago = now - 86400 * 3

    recent = [m for m in mentions if m.timestamp > one_day_ago]
    older = [m for m in mentions if three_days_ago < m.timestamp <= one_day_ago]

    # Calculate average sentiment for each period
    recent_sentiment = sum(m.data.get("sentiment", 0) for m in recent) / len(recent) if recent else 0
    older_sentiment = sum(m.data.get("sentiment", 0) for m in older) / len(older) if older else 0

    # Calculate engagement trend
    recent_engagement = sum(m.data.get("score", 0) for m in recent)
    older_engagement = sum(m.data.get("score", 0) for m in older)

    # Determine trend
    sentiment_change = recent_sentiment - older_sentiment
    if sentiment_change > 0.1:
        sentiment_trend = "improving"
    elif sentiment_change < -0.1:
        sentiment_trend = "declining"
    else:
        sentiment_trend = "stable"

    engagement_trend = "increasing" if recent_engagement > older_engagement * 1.2 else "decreasing" if recent_engagement < older_engagement * 0.8 else "stable"

    return {
        "symbol": symbol,
        "sentiment_trend": sentiment_trend,
        "sentiment_change": round(sentiment_change, 3),
        "recent_sentiment": round(recent_sentiment, 3),
        "older_sentiment": round(older_sentiment, 3),
        "engagement_trend": engagement_trend,
        "recent_mentions": len(recent),
        "older_mentions": len(older),
        "total_mentions": len(mentions),
    }


@tool(args_schema=SentimentInput)
async def detect_sentiment_shifts(symbol: str) -> Dict[str, Any]:
    """
    Detect significant shifts in sentiment that may indicate changing market perception.

    Looks for sudden changes in sentiment score or engagement that could
    precede price movements.
    """
    from data_sources.social.reddit import RedditDataSource

    source = RedditDataSource()
    await source.initialize()

    if not source._is_initialized:
        return {
            "symbol": symbol,
            "error": "Reddit API not configured",
            "shifts_detected": False,
        }

    mentions = await source.get_mentions(symbol, limit=200)

    if len(mentions) < 20:
        return {
            "symbol": symbol,
            "shifts_detected": False,
            "reason": "insufficient_data",
        }

    # Analyze sentiment distribution
    sentiments = [m.data.get("sentiment", 0) for m in mentions]
    scores = [m.data.get("score", 0) for m in mentions]

    # Calculate statistics
    avg_sentiment = sum(sentiments) / len(sentiments)
    avg_score = sum(scores) / len(scores)

    # Check for highly engaged posts (potential catalysts)
    high_engagement = [m for m in mentions if m.data.get("score", 0) > avg_score * 3]

    # Check for extreme sentiment posts
    bullish_extreme = [m for m in mentions if m.data.get("sentiment", 0) > 0.7]
    bearish_extreme = [m for m in mentions if m.data.get("sentiment", 0) < -0.7]

    shifts = []

    if len(high_engagement) > len(mentions) * 0.1:
        shifts.append({
            "type": "high_engagement",
            "description": "Unusual number of highly-engaged posts",
            "count": len(high_engagement),
        })

    if len(bullish_extreme) > len(mentions) * 0.3:
        shifts.append({
            "type": "bullish_momentum",
            "description": "Strong bullish sentiment emerging",
            "count": len(bullish_extreme),
        })

    if len(bearish_extreme) > len(mentions) * 0.3:
        shifts.append({
            "type": "bearish_momentum",
            "description": "Strong bearish sentiment emerging",
            "count": len(bearish_extreme),
        })

    return {
        "symbol": symbol,
        "shifts_detected": len(shifts) > 0,
        "shifts": shifts,
        "average_sentiment": round(avg_sentiment, 3),
        "sentiment_distribution": {
            "bullish": len([s for s in sentiments if s > 0.2]),
            "neutral": len([s for s in sentiments if -0.2 <= s <= 0.2]),
            "bearish": len([s for s in sentiments if s < -0.2]),
        },
        "total_analyzed": len(mentions),
    }


# =============================================================================
# Tool Registry
# =============================================================================

def get_sentiment_tools() -> list:
    """Get all sentiment analysis tools."""
    return [
        get_social_sentiment,
        get_recent_mentions,
        analyze_sentiment_trend,
        detect_sentiment_shifts,
    ]
