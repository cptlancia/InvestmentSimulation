"""Disk-based caching for stock data."""

import os
from datetime import date
from typing import Optional

import diskcache
import pandas as pd


class DataCache:
    """Persistent disk cache to avoid repeated API calls."""

    def __init__(self, cache_dir: str = "data/cache"):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self.cache = diskcache.Cache(cache_dir)
        self.default_expiry = 24 * 60 * 60  # 24 hours in seconds

    def _make_key(self, ticker: str, start_date: date, end_date: date) -> str:
        """Create a unique cache key for the given parameters."""
        return f"{ticker}_{start_date}_{end_date}"

    def get(
        self, ticker: str, start_date: date, end_date: date
    ) -> Optional[pd.DataFrame]:
        """Retrieve cached data if it exists and is not expired."""
        key = self._make_key(ticker, start_date, end_date)
        return self.cache.get(key)

    def set(
        self,
        ticker: str,
        start_date: date,
        end_date: date,
        data: pd.DataFrame,
        expire: Optional[int] = None,
    ) -> None:
        """Store DataFrame to disk cache with timestamp."""
        key = self._make_key(ticker, start_date, end_date)
        self.cache.set(key, data, expire=expire or self.default_expiry)

    def invalidate(self, ticker: str, start_date: date, end_date: date) -> None:
        """Remove specific cached data."""
        key = self._make_key(ticker, start_date, end_date)
        self.cache.delete(key)

    def clear_all(self) -> None:
        """Clear all cached data."""
        self.cache.clear()

    def close(self) -> None:
        """Close the cache connection."""
        self.cache.close()
