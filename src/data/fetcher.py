"""yfinance wrapper for fetching stock data."""

from datetime import date, timedelta
from typing import Dict, List, Optional

import pandas as pd
import yfinance as yf

from .cache import DataCache


class StockDataFetcher:
    """Wrapper around yfinance for consistent data retrieval with caching."""

    def __init__(self, cache: Optional[DataCache] = None):
        self.cache = cache or DataCache()

    def fetch_historical_data(
        self,
        ticker: str,
        start_date: date,
        end_date: date,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """
        Download OHLCV data for a single ticker.

        Args:
            ticker: Stock symbol (e.g., 'AAPL' or 'VOLV-B.ST')
            start_date: Start date for historical data
            end_date: End date for historical data
            use_cache: Whether to use cached data if available

        Returns:
            DataFrame with columns: Open, High, Low, Close, Adj Close, Volume
        """
        # Check cache first
        if use_cache:
            cached = self.cache.get(ticker, start_date, end_date)
            if cached is not None:
                return cached

        # Fetch from yfinance
        stock = yf.Ticker(ticker)
        # Add one day to end_date because yfinance end is exclusive
        data = stock.history(
            start=start_date.isoformat(),
            end=(end_date + timedelta(days=1)).isoformat(),
            auto_adjust=False,
        )

        if data.empty:
            raise ValueError(f"No data found for ticker: {ticker}")

        # Clean up the data
        data = data[["Open", "High", "Low", "Close", "Adj Close", "Volume"]]
        data.index = pd.to_datetime(data.index).date

        # Cache the result
        if use_cache:
            self.cache.set(ticker, start_date, end_date, data)

        return data

    def fetch_multiple_tickers(
        self,
        tickers: List[str],
        start_date: date,
        end_date: date,
        use_cache: bool = True,
    ) -> Dict[str, pd.DataFrame]:
        """
        Batch download data for multiple tickers.

        Args:
            tickers: List of stock symbols
            start_date: Start date for historical data
            end_date: End date for historical data
            use_cache: Whether to use cached data if available

        Returns:
            Dictionary mapping ticker symbols to DataFrames
        """
        results = {}
        for ticker in tickers:
            try:
                results[ticker] = self.fetch_historical_data(
                    ticker, start_date, end_date, use_cache
                )
            except ValueError:
                # Skip tickers with no data
                continue
        return results

    def validate_ticker(self, ticker: str) -> bool:
        """
        Check if a ticker symbol exists by attempting to fetch minimal data.

        Args:
            ticker: Stock symbol to validate

        Returns:
            True if ticker is valid and has data, False otherwise
        """
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            # Check if we got meaningful data back
            return info.get("regularMarketPrice") is not None or info.get("previousClose") is not None
        except Exception:
            return False

    def get_ticker_info(self, ticker: str) -> Dict:
        """
        Get basic information about a ticker.

        Args:
            ticker: Stock symbol

        Returns:
            Dictionary with ticker information
        """
        stock = yf.Ticker(ticker)
        info = stock.info
        return {
            "symbol": ticker,
            "name": info.get("longName") or info.get("shortName", ticker),
            "currency": info.get("currency", "USD"),
            "exchange": info.get("exchange", "Unknown"),
        }
