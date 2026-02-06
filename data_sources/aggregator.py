# =============================================================================
# data_sources/aggregator.py
# =============================================================================
"""
Data aggregator for collecting data from multiple sources.

Provides parallel fetching and unified data access.
"""
import asyncio
from typing import Any, Dict, List, Optional, Type

from config.logging import get_logger
from data_sources.base import BaseDataSource, DataPoint, DataSourceType


logger = get_logger(__name__)


class DataAggregator:
    """
    Aggregates data from multiple data sources.

    Provides parallel fetching and unified access to all data sources.
    """

    def __init__(self):
        """Initialize the aggregator."""
        self._sources: Dict[str, BaseDataSource] = {}
        self._initialized = False

    def register_source(self, source: BaseDataSource) -> None:
        """
        Register a data source.

        Args:
            source: Data source instance to register
        """
        self._sources[source.name] = source
        logger.info(
            "data_source_registered",
            name=source.name,
            type=source.source_type.value,
        )

    async def initialize_all(self) -> Dict[str, bool]:
        """
        Initialize all registered data sources.

        Returns:
            Dictionary of source names to initialization status
        """
        results = {}

        async def init_source(name: str, source: BaseDataSource):
            try:
                await source.initialize()
                return name, True
            except Exception as e:
                logger.error(
                    "data_source_init_failed",
                    name=name,
                    error=str(e)
                )
                return name, False

        tasks = [init_source(name, source) for name, source in self._sources.items()]
        init_results = await asyncio.gather(*tasks)

        for name, success in init_results:
            results[name] = success

        self._initialized = True
        logger.info("data_aggregator_initialized", sources=list(results.keys()))

        return results

    async def fetch_all(
        self,
        symbol: str,
        source_types: Optional[List[DataSourceType]] = None,
        **kwargs,
    ) -> Dict[str, List[DataPoint]]:
        """
        Fetch data from all sources for a symbol.

        Args:
            symbol: Stock symbol
            source_types: Optional list of source types to include
            **kwargs: Additional parameters passed to sources

        Returns:
            Dictionary mapping source names to data points
        """
        results = {}

        async def fetch_from_source(name: str, source: BaseDataSource):
            try:
                # Filter by source type if specified
                if source_types and source.source_type not in source_types:
                    return name, []

                data = await source.fetch_data(symbol, **kwargs)
                return name, data
            except Exception as e:
                logger.error(
                    "data_fetch_failed",
                    source=name,
                    symbol=symbol,
                    error=str(e)
                )
                return name, []

        tasks = [
            fetch_from_source(name, source)
            for name, source in self._sources.items()
        ]
        fetch_results = await asyncio.gather(*tasks)

        for name, data in fetch_results:
            if data:  # Only include non-empty results
                results[name] = data

        logger.info(
            "data_aggregation_complete",
            symbol=symbol,
            sources=len(results),
            total_points=sum(len(d) for d in results.values()),
        )

        return results

    async def fetch_market_data(
        self,
        symbol: str,
        period: str = "1mo",
        interval: str = "1d",
    ) -> List[DataPoint]:
        """
        Fetch market data from market sources.

        Args:
            symbol: Stock symbol
            period: Time period
            interval: Data interval

        Returns:
            List of market data points
        """
        market_sources = [
            source for source in self._sources.values()
            if source.source_type == DataSourceType.MARKET
        ]

        if not market_sources:
            return []

        # Use first market source
        source = market_sources[0]
        return await source.fetch_data(
            symbol,
            data_type="history",
            period=period,
            interval=interval,
        )

    async def fetch_social_sentiment(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Fetch social sentiment from social sources.

        Args:
            symbol: Stock symbol

        Returns:
            Aggregated sentiment data
        """
        social_sources = [
            source for source in self._sources.values()
            if source.source_type == DataSourceType.SOCIAL
        ]

        sentiment_data = {
            "symbol": symbol,
            "sources": [],
            "total_mentions": 0,
            "overall_sentiment": 0,
        }

        for source in social_sources:
            try:
                if hasattr(source, 'get_sentiment_summary'):
                    summary = await source.get_sentiment_summary(symbol)
                    sentiment_data["sources"].append({
                        "name": source.name,
                        **summary,
                    })
                    sentiment_data["total_mentions"] += summary.get("total_mentions", 0)
                    sentiment_data["overall_sentiment"] += summary.get("sentiment_score", 0)
            except Exception as e:
                logger.warning(
                    "sentiment_fetch_failed",
                    source=source.name,
                    error=str(e)
                )

        # Average sentiment
        if sentiment_data["sources"]:
            sentiment_data["overall_sentiment"] /= len(sentiment_data["sources"])

        return sentiment_data

    async def fetch_fundamentals(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Fetch fundamental data from fundamental sources.

        Args:
            symbol: Stock symbol

        Returns:
            Aggregated fundamental data
        """
        fundamental_sources = [
            source for source in self._sources.values()
            if source.source_type == DataSourceType.FUNDAMENTALS
        ]

        fundamentals = {
            "symbol": symbol,
            "metrics": {},
            "financials": [],
        }

        for source in fundamental_sources:
            try:
                if hasattr(source, 'get_key_metrics'):
                    metrics = await source.get_key_metrics(symbol)
                    fundamentals["metrics"].update(metrics)

                if hasattr(source, 'get_financials'):
                    financials = await source.get_financials(symbol)
                    fundamentals["financials"].extend(financials)
            except Exception as e:
                logger.warning(
                    "fundamentals_fetch_failed",
                    source=source.name,
                    error=str(e)
                )

        return fundamentals

    async def fetch_news(
        self,
        symbol: str,
        limit: int = 50,
    ) -> List[DataPoint]:
        """
        Fetch news from news sources.

        Args:
            symbol: Stock symbol
            limit: Maximum articles

        Returns:
            List of news data points
        """
        news_sources = [
            source for source in self._sources.values()
            if source.source_type == DataSourceType.NEWS
        ]

        all_news = []

        for source in news_sources:
            try:
                news = await source.fetch_data(symbol, limit=limit)
                all_news.extend(news)
            except Exception as e:
                logger.warning(
                    "news_fetch_failed",
                    source=source.name,
                    error=str(e)
                )

        # Sort by timestamp, newest first
        all_news.sort(key=lambda x: x.timestamp, reverse=True)

        return all_news[:limit]

    async def health_check_all(self) -> Dict[str, Dict[str, Any]]:
        """
        Run health checks on all sources.

        Returns:
            Dictionary of source names to health status
        """
        results = {}

        async def check_source(name: str, source: BaseDataSource):
            return name, await source.health_check()

        tasks = [check_source(name, source) for name, source in self._sources.items()]
        check_results = await asyncio.gather(*tasks)

        for name, status in check_results:
            results[name] = status

        return results

    async def close_all(self) -> None:
        """Close all data source connections."""
        for source in self._sources.values():
            try:
                await source.close()
            except Exception as e:
                logger.warning(
                    "source_close_error",
                    name=source.name,
                    error=str(e)
                )

        self._initialized = False
        logger.info("data_aggregator_closed")

    def get_source(self, name: str) -> Optional[BaseDataSource]:
        """Get a specific data source by name."""
        return self._sources.get(name)

    def list_sources(self) -> List[str]:
        """List all registered source names."""
        return list(self._sources.keys())


# =============================================================================
# Default Aggregator Factory
# =============================================================================

def create_default_aggregator() -> DataAggregator:
    """
    Create an aggregator with all default data sources.

    Returns:
        Configured DataAggregator
    """
    from data_sources.market.yahoo_finance import YahooFinanceDataSource
    from data_sources.social.reddit import RedditDataSource
    from data_sources.news.finnhub import FinnhubDataSource
    from data_sources.fundamentals.yahoo_fundamentals import YahooFundamentalsDataSource

    aggregator = DataAggregator()

    # Register all sources
    aggregator.register_source(YahooFinanceDataSource())
    aggregator.register_source(RedditDataSource())
    aggregator.register_source(FinnhubDataSource())
    aggregator.register_source(YahooFundamentalsDataSource())

    return aggregator
