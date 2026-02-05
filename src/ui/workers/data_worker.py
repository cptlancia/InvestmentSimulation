"""QThread worker for fetching stock data without blocking UI."""

from datetime import date
from typing import Dict, List, Tuple

import pandas as pd
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot


class DataFetchWorker(QObject):
    """Worker for fetching stock data in a background thread."""

    finished = pyqtSignal(dict)  # Emits {ticker: DataFrame}
    error = pyqtSignal(str)
    progress = pyqtSignal(int, str)  # (percentage, message)

    def __init__(
        self,
        tickers: List[str],
        start_date: date,
        end_date: date,
    ):
        super().__init__()
        self.tickers = tickers
        self.start_date = start_date
        self.end_date = end_date
        self._is_cancelled = False

    @pyqtSlot()
    def run(self):
        """Execute the data fetching."""
        from ...data.fetcher import StockDataFetcher

        results: Dict[str, pd.DataFrame] = {}
        fetcher = StockDataFetcher()
        total = len(self.tickers)

        for i, ticker in enumerate(self.tickers):
            if self._is_cancelled:
                return

            self.progress.emit(
                int((i / total) * 100),
                f"Fetching {ticker}..."
            )

            try:
                data = fetcher.fetch_historical_data(
                    ticker, self.start_date, self.end_date
                )
                results[ticker] = data
            except Exception as e:
                self.error.emit(f"Failed to fetch {ticker}: {str(e)}")
                return

        self.progress.emit(100, "Complete")
        self.finished.emit(results)

    def cancel(self):
        """Cancel the operation."""
        self._is_cancelled = True


class TickerRefreshWorker(QObject):
    """Worker for refreshing ticker list in background."""

    finished = pyqtSignal(int)  # Emits count of tickers loaded
    error = pyqtSignal(str)
    progress = pyqtSignal(int, int, str)  # (current, total, message)

    def __init__(self, ticker_searcher):
        super().__init__()
        self.ticker_searcher = ticker_searcher
        self._is_cancelled = False

    @pyqtSlot()
    def run(self):
        """Execute the ticker refresh."""
        try:
            count = self.ticker_searcher.refresh_tickers(
                progress_callback=self._on_progress
            )
            if not self._is_cancelled:
                self.finished.emit(count)
        except Exception as e:
            self.error.emit(f"Failed to refresh tickers: {str(e)}")

    def _on_progress(self, current: int, total: int, message: str):
        if not self._is_cancelled:
            self.progress.emit(current, total, message)

    def cancel(self):
        """Cancel the operation."""
        self._is_cancelled = True


class MetricsWorker(QObject):
    """Worker for calculating stock metrics in background."""

    finished = pyqtSignal(dict)  # Emits {ticker: {volatility, beta}}
    error = pyqtSignal(str)

    def __init__(self, stock_data: Dict[str, pd.DataFrame], market_ticker: str = "SPY"):
        super().__init__()
        self.stock_data = stock_data
        self.market_ticker = market_ticker
        self._is_cancelled = False

    @pyqtSlot()
    def run(self):
        """Calculate metrics for all stocks."""
        from ...core.metrics import MetricsCalculator
        from ...data.fetcher import StockDataFetcher

        results = {}

        # Determine market index based on stocks
        # Use OMXS30 for Swedish stocks, SPY for US
        has_swedish = any(".ST" in ticker for ticker in self.stock_data.keys())
        market_ticker = "^OMXS30" if has_swedish else "SPY"

        # Fetch market data
        try:
            fetcher = StockDataFetcher()
            # Get date range from stock data
            all_dates = []
            for data in self.stock_data.values():
                if not data.empty:
                    all_dates.extend(data.index)

            if all_dates:
                from datetime import date as date_type
                min_date = min(all_dates)
                max_date = max(all_dates)

                # Convert to date objects if needed
                if hasattr(min_date, 'date'):
                    min_date = min_date.date() if callable(min_date.date) else min_date
                if hasattr(max_date, 'date'):
                    max_date = max_date.date() if callable(max_date.date) else max_date

                # Ensure they are date objects
                if not isinstance(min_date, date_type):
                    min_date = date_type(min_date.year, min_date.month, min_date.day)
                if not isinstance(max_date, date_type):
                    max_date = date_type(max_date.year, max_date.month, max_date.day)

                market_data = fetcher.fetch_historical_data(
                    market_ticker, min_date, max_date
                )
                market_returns = MetricsCalculator.daily_returns(market_data["Adj Close"])
            else:
                market_returns = None
        except Exception:
            market_returns = None

        # Calculate metrics for each stock
        for ticker, data in self.stock_data.items():
            if self._is_cancelled:
                return

            if data.empty:
                continue

            try:
                returns = MetricsCalculator.daily_returns(data["Adj Close"])
                volatility = MetricsCalculator.annualized_volatility(returns)

                beta = None
                if market_returns is not None:
                    beta = MetricsCalculator.beta(returns, market_returns)

                results[ticker] = {
                    "volatility": volatility,
                    "beta": beta,
                }
            except Exception:
                results[ticker] = {
                    "volatility": None,
                    "beta": None,
                }

        self.finished.emit(results)

    def cancel(self):
        """Cancel the operation."""
        self._is_cancelled = True


class TickerValidationWorker(QObject):
    """Validates a ticker exists and has data in yfinance."""

    valid = pyqtSignal(str, str, bool)  # (ticker, name, is_valid)
    error = pyqtSignal(str)

    def __init__(self, ticker: str):
        super().__init__()
        self.ticker = ticker
        self._is_cancelled = False

    @pyqtSlot()
    def run(self):
        """Validate the ticker by fetching minimal data."""
        import yfinance as yf

        if self._is_cancelled:
            return

        try:
            # Try to get ticker info and recent data
            stock = yf.Ticker(self.ticker)

            # Try to fetch 5 days of data to verify it exists
            hist = stock.history(period="5d")

            if hist.empty:
                # No data available
                self.valid.emit(self.ticker, self.ticker, False)
                return

            # Get the company name
            info = stock.info
            name = info.get("longName") or info.get("shortName") or self.ticker

            self.valid.emit(self.ticker, name, True)

        except Exception as e:
            self.valid.emit(self.ticker, self.ticker, False)

    def cancel(self):
        """Cancel the operation."""
        self._is_cancelled = True


class TickerSearchWorker(QObject):
    """Searches for tickers by name using yfinance."""

    results = pyqtSignal(list)  # Emits list of (ticker, name) tuples
    error = pyqtSignal(str)

    def __init__(self, query: str):
        super().__init__()
        self.query = query
        self._is_cancelled = False

    @pyqtSlot()
    def run(self):
        """Search for tickers matching the query."""
        import yfinance as yf

        if self._is_cancelled or not self.query or len(self.query) < 2:
            self.results.emit([])
            return

        try:
            # Use yfinance search functionality
            search_results = []

            # Try direct ticker lookup first
            query_upper = self.query.upper()

            # Check if it might be a direct ticker
            stock = yf.Ticker(query_upper)
            try:
                info = stock.info
                if info.get("regularMarketPrice") or info.get("previousClose"):
                    name = info.get("longName") or info.get("shortName") or query_upper
                    search_results.append((query_upper, name))
            except Exception:
                pass

            # Also try with .ST suffix for Swedish stocks
            if not query_upper.endswith(".ST"):
                stock_st = yf.Ticker(f"{query_upper}.ST")
                try:
                    info = stock_st.info
                    if info.get("regularMarketPrice") or info.get("previousClose"):
                        name = info.get("longName") or info.get("shortName") or f"{query_upper}.ST"
                        search_results.append((f"{query_upper}.ST", name))
                except Exception:
                    pass

            if not self._is_cancelled:
                self.results.emit(search_results)

        except Exception as e:
            if not self._is_cancelled:
                self.results.emit([])

    def cancel(self):
        """Cancel the operation."""
        self._is_cancelled = True
