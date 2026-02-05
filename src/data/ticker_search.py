"""Ticker symbol autocomplete functionality."""

import json
import os
from dataclasses import dataclass
from typing import List, Optional

import requests


@dataclass
class TickerSuggestion:
    """A ticker symbol suggestion for autocomplete."""

    symbol: str
    name: str
    exchange: str

    def display_text(self) -> str:
        """Format for display in autocomplete dropdown."""
        return f"{self.symbol} - {self.name}"


class TickerSearcher:
    """Provides ticker symbol autocomplete functionality."""

    # URLs for fetching ticker lists
    NASDAQ_URL = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=10000&exchange=nasdaq"
    NYSE_URL = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=10000&exchange=nyse"

    def __init__(self, tickers_file: str = "data/tickers.json"):
        self.tickers_file = tickers_file
        self.tickers: List[TickerSuggestion] = []
        self._load_tickers()

    def _load_tickers(self) -> None:
        """Load tickers from the JSON file if it exists."""
        if os.path.exists(self.tickers_file):
            try:
                with open(self.tickers_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.tickers = [
                    TickerSuggestion(
                        symbol=t["symbol"],
                        name=t["name"],
                        exchange=t.get("exchange", ""),
                    )
                    for t in data.get("tickers", [])
                ]
            except (json.JSONDecodeError, KeyError):
                self.tickers = []

    def _save_tickers(self) -> None:
        """Save current tickers to the JSON file."""
        os.makedirs(os.path.dirname(self.tickers_file), exist_ok=True)
        data = {
            "tickers": [
                {"symbol": t.symbol, "name": t.name, "exchange": t.exchange}
                for t in self.tickers
            ]
        }
        with open(self.tickers_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def refresh_tickers(self, progress_callback=None) -> int:
        """
        Download fresh ticker list from the internet.

        Args:
            progress_callback: Optional callback(current, total, message)

        Returns:
            Number of tickers loaded
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        all_tickers = []

        # Fetch US tickers from NASDAQ API
        sources = [
            (self.NASDAQ_URL, "NASDAQ"),
            (self.NYSE_URL, "NYSE"),
        ]

        for i, (url, exchange) in enumerate(sources):
            if progress_callback:
                progress_callback(i, len(sources) + 1, f"Fetching {exchange}...")

            try:
                response = requests.get(url, headers=headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    rows = data.get("data", {}).get("table", {}).get("rows", [])
                    for row in rows:
                        symbol = row.get("symbol", "").strip()
                        name = row.get("name", "").strip()
                        if symbol and name:
                            all_tickers.append(
                                TickerSuggestion(
                                    symbol=symbol, name=name, exchange=exchange
                                )
                            )
            except Exception:
                continue

        # Add common Swedish stocks manually (Yahoo Finance format)
        if progress_callback:
            progress_callback(
                len(sources), len(sources) + 1, "Adding Swedish stocks..."
            )

        swedish_stocks = [
            ("VOLV-B.ST", "Volvo AB", "Stockholm"),
            ("ERIC-B.ST", "Ericsson", "Stockholm"),
            ("ABB.ST", "ABB Ltd", "Stockholm"),
            ("ASSA-B.ST", "ASSA ABLOY", "Stockholm"),
            ("ATCO-A.ST", "Atlas Copco A", "Stockholm"),
            ("ATCO-B.ST", "Atlas Copco B", "Stockholm"),
            ("AZN.ST", "AstraZeneca", "Stockholm"),
            ("BOL.ST", "Boliden", "Stockholm"),
            ("ELUX-B.ST", "Electrolux B", "Stockholm"),
            ("ESSITY-B.ST", "Essity B", "Stockholm"),
            ("EVO.ST", "Evolution", "Stockholm"),
            ("GETI-B.ST", "Getinge B", "Stockholm"),
            ("HEXA-B.ST", "Hexagon B", "Stockholm"),
            ("HM-B.ST", "H&M", "Stockholm"),
            ("INVE-B.ST", "Investor B", "Stockholm"),
            ("KINV-B.ST", "Kinnevik B", "Stockholm"),
            ("NDA-SE.ST", "Nordea Bank", "Stockholm"),
            ("SAND.ST", "Sandvik", "Stockholm"),
            ("SCA-B.ST", "SCA B", "Stockholm"),
            ("SEB-A.ST", "SEB A", "Stockholm"),
            ("SECU-B.ST", "Securitas B", "Stockholm"),
            ("SHB-A.ST", "Handelsbanken A", "Stockholm"),
            ("SKA-B.ST", "Skanska B", "Stockholm"),
            ("SKF-B.ST", "SKF B", "Stockholm"),
            ("SSAB-A.ST", "SSAB A", "Stockholm"),
            ("SSAB-B.ST", "SSAB B", "Stockholm"),
            ("SWED-A.ST", "Swedbank A", "Stockholm"),
            ("SWMA.ST", "Swedish Match", "Stockholm"),
            ("TEL2-B.ST", "Tele2 B", "Stockholm"),
            ("TELIA.ST", "Telia Company", "Stockholm"),
            ("ALFA.ST", "Alfa Laval", "Stockholm"),
            ("SINCH.ST", "Sinch", "Stockholm"),
            ("NIBE-B.ST", "NIBE Industrier B", "Stockholm"),
            ("SAAB-B.ST", "Saab B", "Stockholm"),
            ("OMXS30.ST", "OMX Stockholm 30 Index", "Stockholm"),
        ]

        for symbol, name, exchange in swedish_stocks:
            all_tickers.append(TickerSuggestion(symbol=symbol, name=name, exchange=exchange))

        # Remove duplicates based on symbol
        seen = set()
        unique_tickers = []
        for t in all_tickers:
            if t.symbol not in seen:
                seen.add(t.symbol)
                unique_tickers.append(t)

        self.tickers = unique_tickers
        self._save_tickers()

        if progress_callback:
            progress_callback(
                len(sources) + 1, len(sources) + 1, f"Loaded {len(self.tickers)} tickers"
            )

        return len(self.tickers)

    def search(self, query: str, limit: int = 10) -> List[TickerSuggestion]:
        """
        Search for tickers matching the query.

        Args:
            query: Search string (matches symbol or name)
            limit: Maximum number of results to return

        Returns:
            List of matching ticker suggestions
        """
        if not query:
            return []

        query_upper = query.upper()
        query_lower = query.lower()

        results = []
        exact_matches = []
        prefix_matches = []
        contains_matches = []

        for ticker in self.tickers:
            symbol_upper = ticker.symbol.upper()
            name_lower = ticker.name.lower()

            # Exact symbol match
            if symbol_upper == query_upper:
                exact_matches.append(ticker)
            # Symbol starts with query
            elif symbol_upper.startswith(query_upper):
                prefix_matches.append(ticker)
            # Symbol or name contains query
            elif query_upper in symbol_upper or query_lower in name_lower:
                contains_matches.append(ticker)

        # Combine results: exact matches first, then prefix, then contains
        results = exact_matches + prefix_matches + contains_matches
        return results[:limit]

    def get_all_symbols(self) -> List[str]:
        """Return all available ticker symbols."""
        return [t.symbol for t in self.tickers]
