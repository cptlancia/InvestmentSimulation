"""Portfolio management."""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Tuple

import pandas as pd

from .metrics import MetricsCalculator


@dataclass
class Stock:
    """Represents a single stock with its data."""

    ticker: str
    name: str
    historical_data: Optional[pd.DataFrame] = None
    currency: str = "USD"

    @property
    def daily_returns(self) -> pd.Series:
        """Calculate daily returns from adjusted close prices."""
        if self.historical_data is None or self.historical_data.empty:
            return pd.Series(dtype=float)
        prices = self.historical_data["Adj Close"]
        return MetricsCalculator.daily_returns(prices)

    @property
    def current_price(self) -> float:
        """Get the most recent price."""
        if self.historical_data is None or self.historical_data.empty:
            return 0.0
        return float(self.historical_data["Adj Close"].iloc[-1])

    def get_price_at_date(self, target_date: date) -> Optional[float]:
        """Get price at a specific date."""
        if self.historical_data is None:
            return None
        try:
            return float(self.historical_data.loc[target_date, "Adj Close"])
        except KeyError:
            # Find nearest date
            dates = self.historical_data.index
            valid_dates = [d for d in dates if d <= target_date]
            if valid_dates:
                return float(self.historical_data.loc[max(valid_dates), "Adj Close"])
            return None


@dataclass
class PortfolioAllocation:
    """A stock with its allocation percentage."""

    stock: Stock
    allocation_percent: float


class Portfolio:
    """Manages a collection of stocks with allocation percentages."""

    def __init__(self):
        self._allocations: Dict[str, PortfolioAllocation] = {}

    def add_stock(
        self, ticker: str, name: str, allocation_percent: float
    ) -> None:
        """
        Add a stock to the portfolio.

        Args:
            ticker: Stock symbol
            name: Company name
            allocation_percent: Percentage allocation (0-100)
        """
        stock = Stock(ticker=ticker, name=name)
        self._allocations[ticker] = PortfolioAllocation(
            stock=stock, allocation_percent=allocation_percent
        )

    def remove_stock(self, ticker: str) -> None:
        """Remove a stock from the portfolio."""
        if ticker in self._allocations:
            del self._allocations[ticker]

    def update_allocation(self, ticker: str, new_percent: float) -> None:
        """Update the allocation percentage for a stock."""
        if ticker in self._allocations:
            self._allocations[ticker].allocation_percent = new_percent

    def set_stock_data(self, ticker: str, data: pd.DataFrame) -> None:
        """Set historical data for a stock."""
        if ticker in self._allocations:
            self._allocations[ticker].stock.historical_data = data

    def validate_allocations(self) -> Tuple[bool, str]:
        """
        Check if allocations sum to 100%.

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not self._allocations:
            return False, "Portfolio is empty"

        total = sum(a.allocation_percent for a in self._allocations.values())

        if abs(total - 100.0) < 0.01:  # Allow small floating point error
            return True, ""
        elif total < 100:
            return False, f"Allocations sum to {total:.1f}%, need {100 - total:.1f}% more"
        else:
            return False, f"Allocations sum to {total:.1f}%, {total - 100:.1f}% over"

    @property
    def stocks(self) -> List[Tuple[Stock, float]]:
        """Return list of (stock, allocation_percent) tuples."""
        return [(a.stock, a.allocation_percent) for a in self._allocations.values()]

    @property
    def tickers(self) -> List[str]:
        """Return list of ticker symbols."""
        return list(self._allocations.keys())

    def get_allocation(self, ticker: str) -> Optional[float]:
        """Get allocation percentage for a ticker."""
        if ticker in self._allocations:
            return self._allocations[ticker].allocation_percent
        return None

    def get_stock(self, ticker: str) -> Optional[Stock]:
        """Get stock object for a ticker."""
        if ticker in self._allocations:
            return self._allocations[ticker].stock
        return None

    def get_combined_returns(
        self, start_date: date, end_date: date
    ) -> pd.Series:
        """
        Calculate weighted portfolio returns based on allocations.

        Args:
            start_date: Start date for returns
            end_date: End date for returns

        Returns:
            Series of weighted daily portfolio returns
        """
        if not self._allocations:
            return pd.Series(dtype=float)

        combined = None

        for ticker, alloc in self._allocations.items():
            stock = alloc.stock
            if stock.historical_data is None:
                continue

            # Filter to date range
            mask = (stock.historical_data.index >= start_date) & (
                stock.historical_data.index <= end_date
            )
            filtered = stock.historical_data.loc[mask]

            if filtered.empty:
                continue

            returns = MetricsCalculator.daily_returns(filtered["Adj Close"])
            weighted_returns = returns * (alloc.allocation_percent / 100)

            if combined is None:
                combined = weighted_returns
            else:
                combined = combined.add(weighted_returns, fill_value=0)

        return combined if combined is not None else pd.Series(dtype=float)

    def clear(self) -> None:
        """Remove all stocks from portfolio."""
        self._allocations.clear()

    def __len__(self) -> int:
        return len(self._allocations)

    def __contains__(self, ticker: str) -> bool:
        return ticker in self._allocations
