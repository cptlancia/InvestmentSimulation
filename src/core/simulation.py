"""Investment simulation engine."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum
from typing import Dict, List, Optional

import pandas as pd

from .portfolio import Portfolio


class InvestmentFrequency(Enum):
    """Investment frequency options."""

    DAILY = "Daily"
    WEEKLY = "Weekly"
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"
    YEARLY = "Yearly"

    def days_between(self) -> int:
        """Approximate number of days between investments."""
        return {
            InvestmentFrequency.DAILY: 1,
            InvestmentFrequency.WEEKLY: 7,
            InvestmentFrequency.MONTHLY: 30,
            InvestmentFrequency.QUARTERLY: 91,
            InvestmentFrequency.YEARLY: 365,
        }[self]


@dataclass
class SimulationParameters:
    """Parameters for running a simulation."""

    initial_investment: float
    periodic_investment: float
    frequency: InvestmentFrequency
    commission_fixed: float  # Fixed fee per trade
    commission_percent: float  # Percentage fee (as decimal, e.g., 0.001 for 0.1%)
    start_date: date
    end_date: date


@dataclass
class SimulationResult:
    """Contains simulation output data."""

    dates: List[date]
    portfolio_values: List[float]
    per_stock_values: Dict[str, List[float]]  # {ticker: [value_at_each_date]}
    per_stock_shares: Dict[str, float]  # Final shares held per stock
    per_stock_invested: Dict[str, float]  # Total invested per stock
    price_data: Dict[str, pd.Series] = field(default_factory=dict)  # Raw price data
    invested_over_time: List[float] = field(default_factory=list)  # Cumulative invested at each date
    total_invested: float = 0.0
    final_value: float = 0.0
    total_return_percent: float = 0.0
    total_commissions_paid: float = 0.0
    num_investments: int = 0

    def value_at_date(self, target_date: date) -> Optional[float]:
        """Get portfolio value at a specific date."""
        for i, d in enumerate(self.dates):
            if d >= target_date:
                return self.portfolio_values[i]
        return self.portfolio_values[-1] if self.portfolio_values else None

    def value_at_index(self, index: int) -> float:
        """Get portfolio value at a specific index."""
        if 0 <= index < len(self.portfolio_values):
            return self.portfolio_values[index]
        return 0.0

    def date_at_index(self, index: int) -> Optional[date]:
        """Get date at a specific index."""
        if 0 <= index < len(self.dates):
            return self.dates[index]
        return None

    def stock_value_at_index(self, ticker: str, index: int) -> float:
        """Get a specific stock's value at a given index."""
        if ticker in self.per_stock_values:
            values = self.per_stock_values[ticker]
            if 0 <= index < len(values):
                return values[index]
        return 0.0

    def get_stock_return_percent(self, ticker: str) -> float:
        """Get return percentage for a specific stock."""
        if ticker not in self.per_stock_values or ticker not in self.per_stock_invested:
            return 0.0
        invested = self.per_stock_invested[ticker]
        if invested <= 0:
            return 0.0
        final_value = self.per_stock_values[ticker][-1] if self.per_stock_values[ticker] else 0
        return ((final_value - invested) / invested) * 100


class SimulationEngine:
    """Runs investment simulations based on historical data."""

    def __init__(self, portfolio: Portfolio):
        self.portfolio = portfolio

    def _get_investment_dates(
        self,
        start_date: date,
        end_date: date,
        frequency: InvestmentFrequency,
        trading_dates: List[date],
    ) -> List[date]:
        """
        Generate investment dates based on frequency.

        Args:
            start_date: First investment date
            end_date: Last possible investment date
            frequency: How often to invest
            trading_dates: List of available trading dates

        Returns:
            List of dates when investments should occur
        """
        if not trading_dates:
            return []

        trading_set = set(trading_dates)
        investment_dates = []

        current = start_date
        days_between = frequency.days_between()

        while current <= end_date:
            # Find the nearest trading date on or after current
            check_date = current
            for _ in range(7):  # Check up to 7 days ahead for a trading day
                if check_date in trading_set:
                    if check_date not in investment_dates:
                        investment_dates.append(check_date)
                    break
                check_date += timedelta(days=1)
                if check_date > end_date:
                    break

            current += timedelta(days=days_between)

        return sorted(investment_dates)

    def _calculate_commission(
        self, amount: float, fixed: float, percent: float
    ) -> float:
        """Calculate total commission for a trade."""
        return fixed + (amount * percent)

    def simulate_dca(self, params: SimulationParameters) -> SimulationResult:
        """
        Run dollar-cost averaging simulation.

        Args:
            params: Simulation parameters

        Returns:
            SimulationResult with portfolio values over time
        """
        # Get all trading dates from portfolio
        all_dates = set()
        price_data = {}

        for ticker in self.portfolio.tickers:
            stock = self.portfolio.get_stock(ticker)
            if stock and stock.historical_data is not None:
                stock_dates = list(stock.historical_data.index)
                all_dates.update(stock_dates)
                price_data[ticker] = stock.historical_data["Adj Close"]

        if not all_dates:
            return SimulationResult(
                dates=[],
                portfolio_values=[],
                per_stock_values={},
                per_stock_shares={},
                per_stock_invested={},
                price_data={},
                total_invested=0,
                final_value=0,
                total_return_percent=0,
                total_commissions_paid=0,
                num_investments=0,
            )

        # Filter to simulation date range
        trading_dates = sorted([d for d in all_dates
                               if params.start_date <= d <= params.end_date])

        if not trading_dates:
            return SimulationResult(
                dates=[],
                portfolio_values=[],
                per_stock_values={},
                per_stock_shares={},
                per_stock_invested={},
                price_data={},
                total_invested=0,
                final_value=0,
                total_return_percent=0,
                total_commissions_paid=0,
                num_investments=0,
            )

        # Get investment dates
        investment_dates = self._get_investment_dates(
            params.start_date, params.end_date, params.frequency, trading_dates
        )

        # Track holdings and values
        holdings = {ticker: 0.0 for ticker in self.portfolio.tickers}  # Shares held
        per_stock_invested = {ticker: 0.0 for ticker in self.portfolio.tickers}  # Track invested per stock
        per_stock_history = {ticker: [] for ticker in self.portfolio.tickers}  # Per-stock values over time
        total_invested = 0.0
        invested_so_far = 0.0  # Track cumulative invested for each date
        invested_over_time = []  # List of invested amounts at each date
        total_commissions = 0.0
        num_investments = 0

        result_dates = []
        result_values = []

        # Initial investment
        if investment_dates and params.initial_investment > 0:
            first_date = investment_dates[0]
            amount_after_commission = params.initial_investment - self._calculate_commission(
                params.initial_investment, params.commission_fixed, params.commission_percent
            )
            commission = params.initial_investment - amount_after_commission
            total_commissions += commission

            for ticker in self.portfolio.tickers:
                allocation = self.portfolio.get_allocation(ticker) / 100
                ticker_amount = amount_after_commission * allocation

                if ticker in price_data and first_date in price_data[ticker].index:
                    price = price_data[ticker].loc[first_date]
                    shares = ticker_amount / price
                    holdings[ticker] += shares
                    per_stock_invested[ticker] += ticker_amount

            total_invested += params.initial_investment
            invested_so_far += params.initial_investment
            num_investments += 1

        # Process each trading day
        investment_set = set(investment_dates)

        for current_date in trading_dates:
            # Make periodic investment if this is an investment date
            # (skip first date if initial investment was made)
            if (
                current_date in investment_set
                and params.periodic_investment > 0
                and (num_investments > 0 or params.initial_investment == 0)
            ):
                # Skip the first investment date if we already made initial investment
                if not (num_investments == 1 and current_date == investment_dates[0] and params.initial_investment > 0):
                    amount_after_commission = params.periodic_investment - self._calculate_commission(
                        params.periodic_investment,
                        params.commission_fixed,
                        params.commission_percent,
                    )
                    commission = params.periodic_investment - amount_after_commission
                    total_commissions += commission

                    for ticker in self.portfolio.tickers:
                        allocation = self.portfolio.get_allocation(ticker) / 100
                        ticker_amount = amount_after_commission * allocation

                        if ticker in price_data and current_date in price_data[ticker].index:
                            price = price_data[ticker].loc[current_date]
                            if price > 0:
                                shares = ticker_amount / price
                                holdings[ticker] += shares
                                per_stock_invested[ticker] += ticker_amount

                    total_invested += params.periodic_investment
                    invested_so_far += params.periodic_investment
                    num_investments += 1

            # Calculate current portfolio value and per-stock values
            portfolio_value = 0.0
            for ticker, shares in holdings.items():
                stock_value = 0.0
                if ticker in price_data and current_date in price_data[ticker].index:
                    price = price_data[ticker].loc[current_date]
                    stock_value = shares * price
                    portfolio_value += stock_value
                per_stock_history[ticker].append(stock_value)

            result_dates.append(current_date)
            result_values.append(portfolio_value)
            invested_over_time.append(invested_so_far)

        # Calculate final metrics
        final_value = result_values[-1] if result_values else 0
        total_return_percent = 0.0
        if total_invested > 0:
            total_return_percent = ((final_value - total_invested) / total_invested) * 100

        return SimulationResult(
            dates=result_dates,
            portfolio_values=result_values,
            per_stock_values=per_stock_history,
            per_stock_shares=holdings.copy(),
            per_stock_invested=per_stock_invested,
            price_data=price_data,
            invested_over_time=invested_over_time,
            total_invested=total_invested,
            final_value=final_value,
            total_return_percent=total_return_percent,
            total_commissions_paid=total_commissions,
            num_investments=num_investments,
        )

    def simulate_lump_sum(
        self,
        amount: float,
        commission_fixed: float,
        commission_percent: float,
        start_date: date,
        end_date: date,
    ) -> SimulationResult:
        """
        Run single lump-sum investment simulation.

        Args:
            amount: Total investment amount
            commission_fixed: Fixed commission per trade
            commission_percent: Percentage commission
            start_date: Investment date
            end_date: End date for simulation

        Returns:
            SimulationResult with portfolio values over time
        """
        params = SimulationParameters(
            initial_investment=amount,
            periodic_investment=0,
            frequency=InvestmentFrequency.YEARLY,  # Won't matter since periodic is 0
            commission_fixed=commission_fixed,
            commission_percent=commission_percent,
            start_date=start_date,
            end_date=end_date,
        )
        return self.simulate_dca(params)
