# =============================================================================
# data_sources/news/finnhub.py
# =============================================================================
"""
Finnhub news data source (placeholder implementation).

Uses Yahoo Finance as fallback for news since Finnhub requires API key.
"""
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

from config.logging import get_logger
from data_sources.base import (
    DataPoint,
    DataPointType,
    NewsDataSource,
)


logger = get_logger(__name__)

_executor = ThreadPoolExecutor(max_workers=3)


class FinnhubDataSource(NewsDataSource):
    """
    Finnhub news data source.

    Currently uses Yahoo Finance as fallback for news retrieval.
    Can be extended to use actual Finnhub API with API key.
    """

    def __init__(self):
        super().__init__("finnhub")

    async def initialize(self) -> None:
        """Initialize the data source."""
        self._is_initialized = True
        logger.info("finnhub_initialized", note="using_yahoo_fallback")

    async def validate_connection(self) -> bool:
        """Validate connection."""
        return self._is_initialized

    async def fetch_data(
        self,
        symbol: str,
        **kwargs,
    ) -> List[DataPoint]:
        """Fetch news data."""
        limit = kwargs.get("limit", 50)
        return await self.get_news(symbol, limit)

    async def get_news(
        self,
        symbol: str,
        limit: int = 50,
    ) -> List[DataPoint]:
        """
        Get news articles for a symbol.

        Uses Yahoo Finance news as fallback.

        Args:
            symbol: Stock symbol
            limit: Maximum articles

        Returns:
            List of news data points
        """
        loop = asyncio.get_event_loop()

        def _fetch_news():
            import yfinance as yf
            ticker = yf.Ticker(symbol)
            return ticker.news

        try:
            news_items = await loop.run_in_executor(_executor, _fetch_news)

            data_points = []
            for item in news_items[:limit]:
                data_points.append(DataPoint(
                    source=self.name,
                    source_type=self.source_type,
                    data_type=DataPointType.NEWS,
                    symbol=symbol,
                    timestamp=item.get("providerPublishTime", int(time.time())),
                    data={
                        "title": item.get("title"),
                        "publisher": item.get("publisher"),
                        "link": item.get("link"),
                        "type": item.get("type"),
                    },
                    metadata={
                        "uuid": item.get("uuid"),
                        "related_tickers": item.get("relatedTickers", []),
                    },
                ))

            logger.info(
                "finnhub_news_fetched",
                symbol=symbol,
                count=len(data_points),
            )

            return data_points

        except Exception as e:
            logger.error(
                "finnhub_news_error",
                symbol=symbol,
                error=str(e)
            )
            return []

    async def get_news_sentiment(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Get news sentiment summary.

        Args:
            symbol: Stock symbol

        Returns:
            Sentiment summary (placeholder)
        """
        news = await self.get_news(symbol, limit=20)

        return {
            "symbol": symbol,
            "news_count": len(news),
            "sentiment": "neutral",  # Placeholder - would need NLP
            "recent_headlines": [n.data["title"] for n in news[:5]],
        }
