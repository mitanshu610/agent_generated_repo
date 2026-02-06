# =============================================================================
# data_sources/base.py
# =============================================================================
"""
Base interface for all data sources.

All data source implementations must inherit from BaseDataSource
and implement the required methods.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


# =============================================================================
# Data Types
# =============================================================================

class DataSourceType(str, Enum):
    """Types of data sources."""
    MARKET = "market"
    SOCIAL = "social"
    NEWS = "news"
    FUNDAMENTALS = "fundamentals"


class DataPointType(str, Enum):
    """Types of data points."""
    PRICE = "price"
    OHLCV = "ohlcv"
    QUOTE = "quote"
    SENTIMENT = "sentiment"
    NEWS = "news"
    FINANCIALS = "financials"
    SOCIAL_MENTION = "social_mention"
    TECHNICAL = "technical"


# =============================================================================
# Data Point
# =============================================================================

@dataclass
class DataPoint:
    """
    Standardized data point from any data source.

    Attributes:
        source: Name of the data source
        source_type: Type of data source
        data_type: Type of data point
        symbol: Stock/asset symbol
        timestamp: Unix epoch timestamp
        data: Actual data payload
        metadata: Additional metadata
    """
    source: str
    source_type: DataSourceType
    data_type: DataPointType
    symbol: str
    timestamp: int
    data: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def datetime(self) -> datetime:
        """Get timestamp as datetime object."""
        return datetime.fromtimestamp(self.timestamp)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "source": self.source,
            "source_type": self.source_type.value,
            "data_type": self.data_type.value,
            "symbol": self.symbol,
            "timestamp": self.timestamp,
            "data": self.data,
            "metadata": self.metadata,
        }


# =============================================================================
# Base Data Source
# =============================================================================

class BaseDataSource(ABC):
    """
    Abstract base class for all data sources.

    All data source implementations must inherit from this class
    and implement the required abstract methods.
    """

    def __init__(self, name: str, source_type: DataSourceType):
        """
        Initialize data source.

        Args:
            name: Unique name for this data source
            source_type: Type of data source
        """
        self.name = name
        self.source_type = source_type
        self._is_initialized = False

    @abstractmethod
    async def initialize(self) -> None:
        """
        Initialize the data source (connect to APIs, etc.).

        Must be called before fetching data.
        """
        pass

    @abstractmethod
    async def fetch_data(
        self,
        symbol: str,
        **kwargs,
    ) -> List[DataPoint]:
        """
        Fetch data for a symbol.

        Args:
            symbol: Stock/asset symbol
            **kwargs: Source-specific parameters

        Returns:
            List of DataPoint objects
        """
        pass

    @abstractmethod
    async def validate_connection(self) -> bool:
        """
        Validate that the data source connection is working.

        Returns:
            True if connection is valid
        """
        pass

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform a health check on the data source.

        Returns:
            Health check results including status and details
        """
        try:
            is_valid = await self.validate_connection()
            return {
                "name": self.name,
                "source_type": self.source_type.value,
                "status": "healthy" if is_valid else "unhealthy",
                "initialized": self._is_initialized,
            }
        except Exception as e:
            return {
                "name": self.name,
                "source_type": self.source_type.value,
                "status": "error",
                "error": str(e),
                "initialized": self._is_initialized,
            }

    async def close(self) -> None:
        """
        Close the data source connection.

        Override if cleanup is needed.
        """
        self._is_initialized = False


# =============================================================================
# Market Data Source Base
# =============================================================================

class MarketDataSource(BaseDataSource):
    """Base class for market data sources (price, OHLCV, etc.)."""

    def __init__(self, name: str):
        super().__init__(name, DataSourceType.MARKET)

    @abstractmethod
    async def get_current_price(self, symbol: str) -> Optional[float]:
        """Get current price for a symbol."""
        pass

    @abstractmethod
    async def get_historical_prices(
        self,
        symbol: str,
        period: str = "1mo",
        interval: str = "1d",
    ) -> List[DataPoint]:
        """
        Get historical price data.

        Args:
            symbol: Stock symbol
            period: Time period (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max)
            interval: Data interval (1m, 2m, 5m, 15m, 30m, 60m, 90m, 1h, 1d, 5d, 1wk, 1mo, 3mo)

        Returns:
            List of OHLCV data points
        """
        pass


# =============================================================================
# Social Data Source Base
# =============================================================================

class SocialDataSource(BaseDataSource):
    """Base class for social media data sources."""

    def __init__(self, name: str):
        super().__init__(name, DataSourceType.SOCIAL)

    @abstractmethod
    async def get_mentions(
        self,
        symbol: str,
        subreddits: Optional[List[str]] = None,
        limit: int = 100,
    ) -> List[DataPoint]:
        """
        Get social media mentions for a symbol.

        Args:
            symbol: Stock symbol
            subreddits: List of subreddits to search
            limit: Maximum number of results

        Returns:
            List of mention data points
        """
        pass

    @abstractmethod
    async def get_sentiment_summary(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Get aggregated sentiment summary for a symbol.

        Returns:
            Sentiment summary with counts and scores
        """
        pass


# =============================================================================
# News Data Source Base
# =============================================================================

class NewsDataSource(BaseDataSource):
    """Base class for news data sources."""

    def __init__(self, name: str):
        super().__init__(name, DataSourceType.NEWS)

    @abstractmethod
    async def get_news(
        self,
        symbol: str,
        limit: int = 50,
    ) -> List[DataPoint]:
        """
        Get news articles for a symbol.

        Args:
            symbol: Stock symbol
            limit: Maximum number of articles

        Returns:
            List of news data points
        """
        pass


# =============================================================================
# Fundamentals Data Source Base
# =============================================================================

class FundamentalsDataSource(BaseDataSource):
    """Base class for fundamental data sources."""

    def __init__(self, name: str):
        super().__init__(name, DataSourceType.FUNDAMENTALS)

    @abstractmethod
    async def get_financials(
        self,
        symbol: str,
    ) -> List[DataPoint]:
        """
        Get financial statements for a symbol.

        Returns:
            List of financial data points
        """
        pass

    @abstractmethod
    async def get_key_metrics(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Get key financial metrics for a symbol.

        Returns:
            Dictionary of key metrics
        """
        pass
