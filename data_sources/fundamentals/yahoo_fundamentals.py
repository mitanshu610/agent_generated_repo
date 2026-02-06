# =============================================================================
# data_sources/fundamentals/yahoo_fundamentals.py
# =============================================================================
"""
Yahoo Finance fundamentals data source.

Provides financial statements, key ratios, and company metrics.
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
    FundamentalsDataSource,
)
from utils.circuit_breaker import circuit_breaker


logger = get_logger(__name__)

_executor = ThreadPoolExecutor(max_workers=5)


class YahooFundamentalsDataSource(FundamentalsDataSource):
    """
    Yahoo Finance fundamentals data source.

    Provides financial statements, ratios, and company metrics.
    """

    def __init__(self):
        super().__init__("yahoo_fundamentals")

    async def initialize(self) -> None:
        """Initialize the data source."""
        self._is_initialized = True
        logger.info("yahoo_fundamentals_initialized")

    async def validate_connection(self) -> bool:
        """Validate connection."""
        try:
            metrics = await self.get_key_metrics("AAPL")
            return "market_cap" in metrics
        except Exception:
            return False

    @circuit_breaker("yahoo_fundamentals", fail_max=5, reset_timeout=60)
    async def fetch_data(
        self,
        symbol: str,
        **kwargs,
    ) -> List[DataPoint]:
        """Fetch fundamentals data."""
        data_type = kwargs.get("data_type", "all")

        if data_type == "financials":
            return await self.get_financials(symbol)
        elif data_type == "metrics":
            metrics = await self.get_key_metrics(symbol)
            return [DataPoint(
                source=self.name,
                source_type=self.source_type,
                data_type=DataPointType.FINANCIALS,
                symbol=symbol,
                timestamp=int(time.time()),
                data=metrics,
            )]
        else:
            # Return all
            financials = await self.get_financials(symbol)
            metrics = await self.get_key_metrics(symbol)
            financials.append(DataPoint(
                source=self.name,
                source_type=self.source_type,
                data_type=DataPointType.FINANCIALS,
                symbol=symbol,
                timestamp=int(time.time()),
                data={"key_metrics": metrics},
            ))
            return financials

    async def get_financials(
        self,
        symbol: str,
    ) -> List[DataPoint]:
        """
        Get financial statements.

        Returns income statement, balance sheet, and cash flow data.
        """
        loop = asyncio.get_event_loop()

        def _fetch_financials():
            ticker = yf.Ticker(symbol)
            return {
                "income_statement": ticker.income_stmt,
                "balance_sheet": ticker.balance_sheet,
                "cash_flow": ticker.cash_flow,
            }

        try:
            financials = await loop.run_in_executor(_executor, _fetch_financials)

            data_points = []

            # Process income statement
            if financials["income_statement"] is not None and not financials["income_statement"].empty:
                for col in financials["income_statement"].columns[:4]:  # Last 4 periods
                    period_data = financials["income_statement"][col].to_dict()
                    # Clean NaN values
                    period_data = {k: (v if v == v else None) for k, v in period_data.items()}

                    data_points.append(DataPoint(
                        source=self.name,
                        source_type=self.source_type,
                        data_type=DataPointType.FINANCIALS,
                        symbol=symbol,
                        timestamp=int(col.timestamp()) if hasattr(col, 'timestamp') else int(time.time()),
                        data={
                            "statement_type": "income_statement",
                            "period": str(col),
                            **{str(k): v for k, v in period_data.items()},
                        },
                    ))

            # Process balance sheet
            if financials["balance_sheet"] is not None and not financials["balance_sheet"].empty:
                for col in financials["balance_sheet"].columns[:4]:
                    period_data = financials["balance_sheet"][col].to_dict()
                    period_data = {k: (v if v == v else None) for k, v in period_data.items()}

                    data_points.append(DataPoint(
                        source=self.name,
                        source_type=self.source_type,
                        data_type=DataPointType.FINANCIALS,
                        symbol=symbol,
                        timestamp=int(col.timestamp()) if hasattr(col, 'timestamp') else int(time.time()),
                        data={
                            "statement_type": "balance_sheet",
                            "period": str(col),
                            **{str(k): v for k, v in period_data.items()},
                        },
                    ))

            logger.info(
                "yahoo_fundamentals_fetched",
                symbol=symbol,
                count=len(data_points),
            )

            return data_points

        except Exception as e:
            logger.error(
                "yahoo_fundamentals_error",
                symbol=symbol,
                error=str(e)
            )
            return []

    async def get_key_metrics(
        self,
        symbol: str,
    ) -> Dict[str, Any]:
        """
        Get key financial metrics.

        Returns valuation ratios, profitability metrics, etc.
        """
        loop = asyncio.get_event_loop()

        def _fetch_metrics():
            ticker = yf.Ticker(symbol)
            info = ticker.info

            return {
                # Valuation
                "market_cap": info.get("marketCap"),
                "enterprise_value": info.get("enterpriseValue"),
                "pe_ratio": info.get("trailingPE"),
                "forward_pe": info.get("forwardPE"),
                "peg_ratio": info.get("pegRatio"),
                "price_to_book": info.get("priceToBook"),
                "price_to_sales": info.get("priceToSalesTrailing12Months"),
                "ev_to_revenue": info.get("enterpriseToRevenue"),
                "ev_to_ebitda": info.get("enterpriseToEbitda"),

                # Profitability
                "profit_margin": info.get("profitMargins"),
                "operating_margin": info.get("operatingMargins"),
                "return_on_equity": info.get("returnOnEquity"),
                "return_on_assets": info.get("returnOnAssets"),
                "gross_margin": info.get("grossMargins"),

                # Growth
                "revenue_growth": info.get("revenueGrowth"),
                "earnings_growth": info.get("earningsGrowth"),
                "earnings_quarterly_growth": info.get("earningsQuarterlyGrowth"),

                # Financial Health
                "total_debt": info.get("totalDebt"),
                "total_cash": info.get("totalCash"),
                "debt_to_equity": info.get("debtToEquity"),
                "current_ratio": info.get("currentRatio"),
                "quick_ratio": info.get("quickRatio"),

                # Dividends
                "dividend_yield": info.get("dividendYield"),
                "dividend_rate": info.get("dividendRate"),
                "payout_ratio": info.get("payoutRatio"),
                "five_year_avg_dividend_yield": info.get("fiveYearAvgDividendYield"),

                # Share Stats
                "shares_outstanding": info.get("sharesOutstanding"),
                "float_shares": info.get("floatShares"),
                "shares_short": info.get("sharesShort"),
                "short_ratio": info.get("shortRatio"),
                "short_percent_of_float": info.get("shortPercentOfFloat"),

                # Analyst
                "target_high_price": info.get("targetHighPrice"),
                "target_low_price": info.get("targetLowPrice"),
                "target_mean_price": info.get("targetMeanPrice"),
                "recommendation_mean": info.get("recommendationMean"),
                "number_of_analyst_opinions": info.get("numberOfAnalystOpinions"),

                # Company Info
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "employees": info.get("fullTimeEmployees"),
            }

        try:
            metrics = await loop.run_in_executor(_executor, _fetch_metrics)

            # Clean None and NaN values
            metrics = {k: v for k, v in metrics.items() if v is not None and v == v}

            logger.info(
                "yahoo_metrics_fetched",
                symbol=symbol,
                metrics_count=len(metrics),
            )

            return metrics

        except Exception as e:
            logger.error(
                "yahoo_metrics_error",
                symbol=symbol,
                error=str(e)
            )
            return {}

    async def get_insider_transactions(
        self,
        symbol: str,
    ) -> List[Dict[str, Any]]:
        """
        Get recent insider transactions.

        Returns:
            List of insider transaction records
        """
        loop = asyncio.get_event_loop()

        def _fetch_insiders():
            ticker = yf.Ticker(symbol)
            insiders = ticker.insider_transactions
            if insiders is None or insiders.empty:
                return []
            return insiders.to_dict(orient="records")

        try:
            transactions = await loop.run_in_executor(_executor, _fetch_insiders)

            # Clean and format
            cleaned = []
            for t in transactions[:20]:  # Last 20 transactions
                cleaned.append({
                    "shares": t.get("Shares"),
                    "value": t.get("Value"),
                    "transaction": t.get("Transaction"),
                    "insider": t.get("Insider"),
                    "start_date": str(t.get("Start Date")) if t.get("Start Date") else None,
                })

            return cleaned

        except Exception as e:
            logger.error(
                "yahoo_insiders_error",
                symbol=symbol,
                error=str(e)
            )
            return []

    async def get_recommendations(
        self,
        symbol: str,
    ) -> List[Dict[str, Any]]:
        """
        Get analyst recommendations history.

        Returns:
            List of recommendation records
        """
        loop = asyncio.get_event_loop()

        def _fetch_recommendations():
            ticker = yf.Ticker(symbol)
            recs = ticker.recommendations
            if recs is None or recs.empty:
                return []
            return recs.tail(20).to_dict(orient="records")

        try:
            recommendations = await loop.run_in_executor(_executor, _fetch_recommendations)
            return recommendations

        except Exception as e:
            logger.error(
                "yahoo_recommendations_error",
                symbol=symbol,
                error=str(e)
            )
            return []
