# =============================================================================
# data_sources/social/reddit.py
# =============================================================================
"""
Reddit data source implementation.

Uses PRAW library for Reddit API access to monitor stock discussions.
"""
import asyncio
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

from config.logging import get_logger
from config.settings import loaded_config
from data_sources.base import (
    DataPoint,
    DataPointType,
    SocialDataSource,
)
from utils.circuit_breaker import circuit_breaker


logger = get_logger(__name__)

# Thread pool for sync praw calls
_executor = ThreadPoolExecutor(max_workers=3)

# Default subreddits for stock discussions
DEFAULT_SUBREDDITS = [
    "wallstreetbets",
    "stocks",
    "investing",
    "options",
    "StockMarket",
]

# Common stock ticker pattern
TICKER_PATTERN = re.compile(r'\$([A-Z]{1,5})\b|\b([A-Z]{2,5})\b')


class RedditDataSource(SocialDataSource):
    """
    Reddit data source for social sentiment analysis.

    Monitors stock-related subreddits for mentions and sentiment.
    """

    def __init__(self):
        super().__init__("reddit")
        self._reddit = None

    async def initialize(self) -> None:
        """Initialize Reddit API connection."""
        loop = asyncio.get_event_loop()

        def _init_reddit():
            import praw
            return praw.Reddit(
                client_id=loaded_config.reddit_client_id,
                client_secret=loaded_config.reddit_client_secret,
                user_agent=loaded_config.reddit_user_agent,
            )

        try:
            if (loaded_config.reddit_client_id and
                loaded_config.reddit_client_secret):
                self._reddit = await loop.run_in_executor(_executor, _init_reddit)
                self._is_initialized = True
                logger.info("reddit_initialized")
            else:
                logger.warning("reddit_not_configured")
                self._is_initialized = False
        except Exception as e:
            logger.error("reddit_init_error", error=str(e))
            self._is_initialized = False

    async def validate_connection(self) -> bool:
        """Validate Reddit API connection."""
        if not self._reddit:
            return False

        loop = asyncio.get_event_loop()

        def _validate():
            # Try to access a subreddit
            subreddit = self._reddit.subreddit("stocks")
            # This should not raise if connection is valid
            _ = subreddit.display_name
            return True

        try:
            return await loop.run_in_executor(_executor, _validate)
        except Exception as e:
            logger.error("reddit_validation_failed", error=str(e))
            return False

    @circuit_breaker("reddit", fail_max=5, reset_timeout=60)
    async def fetch_data(
        self,
        symbol: str,
        **kwargs,
    ) -> List[DataPoint]:
        """
        Fetch Reddit data for a symbol.

        Args:
            symbol: Stock symbol to search for
            **kwargs: Additional parameters

        Returns:
            List of DataPoint objects
        """
        subreddits = kwargs.get("subreddits", DEFAULT_SUBREDDITS)
        limit = kwargs.get("limit", 100)

        return await self.get_mentions(symbol, subreddits, limit)

    async def get_mentions(
        self,
        symbol: str,
        subreddits: Optional[List[str]] = None,
        limit: int = 100,
    ) -> List[DataPoint]:
        """
        Get Reddit mentions for a stock symbol.

        Args:
            symbol: Stock symbol
            subreddits: Subreddits to search
            limit: Maximum posts per subreddit

        Returns:
            List of mention data points
        """
        if not self._reddit:
            logger.warning("reddit_not_initialized")
            return []

        subreddits = subreddits or DEFAULT_SUBREDDITS
        loop = asyncio.get_event_loop()

        def _fetch_mentions():
            mentions = []
            search_terms = [symbol, f"${symbol}"]

            for subreddit_name in subreddits:
                try:
                    subreddit = self._reddit.subreddit(subreddit_name)

                    for term in search_terms:
                        for post in subreddit.search(
                            term,
                            sort="new",
                            time_filter="week",
                            limit=limit // len(subreddits),
                        ):
                            mentions.append({
                                "title": post.title,
                                "selftext": post.selftext[:500] if post.selftext else "",
                                "score": post.score,
                                "num_comments": post.num_comments,
                                "created_utc": int(post.created_utc),
                                "subreddit": subreddit_name,
                                "url": post.url,
                                "author": str(post.author) if post.author else None,
                                "upvote_ratio": post.upvote_ratio,
                            })

                except Exception as e:
                    logger.warning(
                        "reddit_subreddit_error",
                        subreddit=subreddit_name,
                        error=str(e)
                    )

            return mentions

        try:
            mentions = await loop.run_in_executor(_executor, _fetch_mentions)

            data_points = []
            for mention in mentions:
                # Simple sentiment scoring based on upvotes
                sentiment = self._calculate_sentiment(mention)

                data_points.append(DataPoint(
                    source=self.name,
                    source_type=self.source_type,
                    data_type=DataPointType.SOCIAL_MENTION,
                    symbol=symbol,
                    timestamp=mention["created_utc"],
                    data={
                        "title": mention["title"],
                        "content": mention["selftext"],
                        "score": mention["score"],
                        "comments": mention["num_comments"],
                        "sentiment": sentiment,
                        "upvote_ratio": mention["upvote_ratio"],
                    },
                    metadata={
                        "subreddit": mention["subreddit"],
                        "url": mention["url"],
                        "author": mention["author"],
                    },
                ))

            logger.info(
                "reddit_mentions_fetched",
                symbol=symbol,
                count=len(data_points),
            )

            return data_points

        except Exception as e:
            logger.error(
                "reddit_mentions_error",
                symbol=symbol,
                error=str(e)
            )
            return []

    async def get_sentiment_summary(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Get aggregated sentiment summary for a symbol.

        Args:
            symbol: Stock symbol

        Returns:
            Sentiment summary
        """
        mentions = await self.get_mentions(symbol, limit=200)

        if not mentions:
            return {
                "symbol": symbol,
                "total_mentions": 0,
                "sentiment_score": 0,
                "bullish_ratio": 0,
                "average_score": 0,
            }

        sentiments = [m.data.get("sentiment", 0) for m in mentions]
        scores = [m.data.get("score", 0) for m in mentions]

        bullish_count = sum(1 for s in sentiments if s > 0)
        bearish_count = sum(1 for s in sentiments if s < 0)
        total = len(sentiments)

        return {
            "symbol": symbol,
            "total_mentions": total,
            "sentiment_score": sum(sentiments) / total if total else 0,
            "bullish_count": bullish_count,
            "bearish_count": bearish_count,
            "neutral_count": total - bullish_count - bearish_count,
            "bullish_ratio": bullish_count / total if total else 0,
            "average_score": sum(scores) / total if total else 0,
            "total_engagement": sum(scores),
        }

    def _calculate_sentiment(self, mention: Dict[str, Any]) -> float:
        """
        Calculate simple sentiment score for a mention.

        Uses engagement metrics as proxy for sentiment.
        Score range: -1.0 to 1.0

        Args:
            mention: Mention data

        Returns:
            Sentiment score
        """
        upvote_ratio = mention.get("upvote_ratio", 0.5)
        score = mention.get("score", 0)

        # Normalize upvote ratio to -1 to 1
        # 0.5 ratio = neutral (0), 1.0 = bullish (1), 0.0 = bearish (-1)
        ratio_sentiment = (upvote_ratio - 0.5) * 2

        # Weight by engagement (log scale to prevent outliers)
        import math
        engagement_weight = min(1.0, math.log10(max(1, score)) / 3)

        return ratio_sentiment * (0.5 + 0.5 * engagement_weight)

    async def get_hot_posts(
        self,
        subreddits: Optional[List[str]] = None,
        limit: int = 25,
    ) -> List[DataPoint]:
        """
        Get hot posts from stock subreddits.

        Returns:
            List of hot post data points
        """
        if not self._reddit:
            return []

        subreddits = subreddits or DEFAULT_SUBREDDITS
        loop = asyncio.get_event_loop()

        def _fetch_hot():
            posts = []
            for subreddit_name in subreddits:
                try:
                    subreddit = self._reddit.subreddit(subreddit_name)
                    for post in subreddit.hot(limit=limit // len(subreddits)):
                        # Extract potential tickers from title
                        tickers = self._extract_tickers(post.title)

                        posts.append({
                            "title": post.title,
                            "score": post.score,
                            "num_comments": post.num_comments,
                            "created_utc": int(post.created_utc),
                            "subreddit": subreddit_name,
                            "tickers": tickers,
                            "url": post.url,
                        })
                except Exception as e:
                    logger.warning(
                        "reddit_hot_error",
                        subreddit=subreddit_name,
                        error=str(e)
                    )
            return posts

        try:
            posts = await loop.run_in_executor(_executor, _fetch_hot)

            return [
                DataPoint(
                    source=self.name,
                    source_type=self.source_type,
                    data_type=DataPointType.SOCIAL_MENTION,
                    symbol=",".join(p["tickers"]) if p["tickers"] else "GENERAL",
                    timestamp=p["created_utc"],
                    data={
                        "title": p["title"],
                        "score": p["score"],
                        "comments": p["num_comments"],
                        "tickers_mentioned": p["tickers"],
                    },
                    metadata={
                        "subreddit": p["subreddit"],
                        "url": p["url"],
                    },
                )
                for p in posts
            ]

        except Exception as e:
            logger.error("reddit_hot_error", error=str(e))
            return []

    def _extract_tickers(self, text: str) -> List[str]:
        """Extract potential stock tickers from text."""
        matches = TICKER_PATTERN.findall(text)
        tickers = set()
        for match in matches:
            ticker = match[0] or match[1]
            if ticker and len(ticker) >= 2:
                # Filter out common words
                common_words = {"THE", "AND", "FOR", "ARE", "BUT", "NOT", "YOU",
                               "ALL", "CAN", "HER", "WAS", "ONE", "OUR", "OUT"}
                if ticker not in common_words:
                    tickers.add(ticker)
        return list(tickers)
