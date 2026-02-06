# =============================================================================
# data_sources/market/yahoo_finance.py
# =============================================================================
"""
Yahoo Finance data source implementation.

Uses yfinance library for market data retrieval.
"""
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

import yfinance as yf

from config.logging import get_logger
from data_sources.base import (
    DataPoint,
    DataPointType,
    DataSourceType,
    MarketDataSource,
)
from utils.circuit_breaker import circuit_breaker


logger = get_logger(__name__)

# Thread pool for sync yfinance calls
_executor = ThreadPoolExecutor(max_workers=5)


class YahooFinanceDataSource(MarketDataSource):
    """
    Yahoo Finance data source for market data.

    Provides historical prices, current quotes, and company info.
    """

    def __init__(self):
        super().__init__("yahoo_finance")
        self._cache: Dict[str, Any] = {}

    async def initialize(self) -> None:
        """Initialize the data source."""
        self._is_initialized = True
        logger.info("yahoo_finance_initialized")

    async def validate_connection(self) -> bool:
        """Validate connection by fetching a known ticker."""
        try:
            price = await self.get_current_price("AAPL")
            return price is not None and price > 0
        except Exception as e:
            logger.error("yahoo_finance_validation_failed", error=str(e))
            return False

    @circuit_breaker("yahoo_finance", fail_max=5, reset_timeout=60)
    async def fetch_data(
        self,
        symbol: str,
        data_type: str = "quote",
        **kwargs,
    ) -> List[DataPoint]:
        """
        Fetch data for a symbol.

        Args:
            symbol: Stock symbol
            data_type: Type of data (quote, history, info)
            **kwargs: Additional parameters

        Returns:
            List of DataPoint objects
        """
        if data_type == "quote":
            return await self._fetch_quote(symbol)
        elif data_type == "history":
            period = kwargs.get("period", "1mo")
            interval = kwargs.get("interval", "1d")
            return await self.get_historical_prices(symbol, period, interval)
        elif data_type == "info":
            return await self._fetch_info(symbol)
        else:
            raise ValueError(f"Unknown data type: {data_type}")

    async def get_current_price(self, symbol: str) -> Optional[float]:
        """Get current price for a symbol."""
        loop = asyncio.get_event_loop()

        def _get_price():
            ticker = yf.Ticker(symbol)
            info = ticker.info
            return info.get("currentPrice") or info.get("regularMarketPrice")

        try:
            price = await loop.run_in_executor(_executor, _get_price)
            return price
        except Exception as e:
            logger.error(
                "yahoo_finance_price_error",
                symbol=symbol,
                error=str(e)
            )
            return None

    async def get_historical_prices(
        self,
        symbol: str,
        period: str = "1mo",
        interval: str = "1d",
    ) -> List[DataPoint]:
        """
        Get historical OHLCV data.

        Args:
            symbol: Stock symbol
            period: Time period
            interval: Data interval

        Returns:
            List of OHLCV data points
        """
        loop = asyncio.get_event_loop()

        def _get_history():
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=interval)
            return df

        try:
            df = await loop.run_in_executor(_executor, _get_history)

            data_points = []
            for idx, row in df.iterrows():
                timestamp = int(idx.timestamp())
                data_points.append(DataPoint(
                    source=self.name,
                    source_type=self.source_type,
                    data_type=DataPointType.OHLCV,
                    symbol=symbol,
                    timestamp=timestamp,
                    data={
                        "open": row["Open"],
                        "high": row["High"],
                        "low": row["Low"],
                        "close": row["Close"],
                        "volume": row["Volume"],
                    },
                    metadata={
                        "period": period,
                        "interval": interval,
                    },
                ))

            logger.info(
                "yahoo_finance_history_fetched",
                symbol=symbol,
                period=period,
                interval=interval,
                count=len(data_points),
            )

            return data_points

        except Exception as e:
            logger.error(
                "yahoo_finance_history_error",
                symbol=symbol,
                error=str(e)
            )
            return []

    async def _fetch_quote(self, symbol: str) -> List[DataPoint]:
        """Fetch current quote data."""
        loop = asyncio.get_event_loop()

        def _get_quote():
            ticker = yf.Ticker(symbol)
            return ticker.info

        try:
            info = await loop.run_in_executor(_executor, _get_quote)

            return [DataPoint(
                source=self.name,
                source_type=self.source_type,
                data_type=DataPointType.QUOTE,
                symbol=symbol,
                timestamp=int(time.time()),
                data={
                    "price": info.get("currentPrice") or info.get("regularMarketPrice"),
                    "previous_close": info.get("previousClose"),
                    "open": info.get("open") or info.get("regularMarketOpen"),
                    "day_high": info.get("dayHigh") or info.get("regularMarketDayHigh"),
                    "day_low": info.get("dayLow") or info.get("regularMarketDayLow"),
                    "volume": info.get("volume") or info.get("regularMarketVolume"),
                    "market_cap": info.get("marketCap"),
                    "pe_ratio": info.get("trailingPE"),
                    "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
                    "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
                },
                metadata={
                    "currency": info.get("currency"),
                    "exchange": info.get("exchange"),
                },
            )]

        except Exception as e:
            logger.error(
                "yahoo_finance_quote_error",
                symbol=symbol,
                error=str(e)
            )
            return []

    async def _fetch_info(self, symbol: str) -> List[DataPoint]:
        """Fetch company info."""
        loop = asyncio.get_event_loop()

        def _get_info():
            ticker = yf.Ticker(symbol)
            return ticker.info

        try:
            info = await loop.run_in_executor(_executor, _get_info)

            return [DataPoint(
                source=self.name,
                source_type=self.source_type,
                data_type=DataPointType.FINANCIALS,
                symbol=symbol,
                timestamp=int(time.time()),
                data={
                    "name": info.get("shortName") or info.get("longName"),
                    "sector": info.get("sector"),
                    "industry": info.get("industry"),
                    "description": info.get("longBusinessSummary"),
                    "employees": info.get("fullTimeEmployees"),
                    "website": info.get("website"),
                    "country": info.get("country"),
                },
            )]

        except Exception as e:
            logger.error(
                "yahoo_finance_info_error",
                symbol=symbol,
                error=str(e)
            )
            return []

    async def get_technical_indicators(
        self,
        symbol: str,
        period: str = "3mo",
    ) -> Dict[str, Any]:
        """
        Calculate basic technical indicators.

        Returns:
            Dictionary with SMA, EMA, RSI approximations
        """
        prices = await self.get_historical_prices(symbol, period, "1d")

        if len(prices) < 20:
            return {}

        closes = [p.data["close"] for p in prices]

        # Simple moving averages
        sma_20 = sum(closes[-20:]) / 20 if len(closes) >= 20 else None
        sma_50 = sum(closes[-50:]) / 50 if len(closes) >= 50 else None

        # Current price
        current = closes[-1] if closes else None

        # Simple trend detection
        trend = None
        if sma_20 and current:
            if current > sma_20:
                trend = "bullish"
            else:
                trend = "bearish"

        return {
            "sma_20": sma_20,
            "sma_50": sma_50,
            "current_price": current,
            "trend": trend,
            "data_points": len(prices),
        }
