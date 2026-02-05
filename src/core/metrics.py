"""Volatility and risk metric calculations."""

import numpy as np
import pandas as pd


class MetricsCalculator:
    """Calculates volatility and risk metrics for stocks and portfolios."""

    TRADING_DAYS_PER_YEAR = 252

    @staticmethod
    def daily_returns(prices: pd.Series) -> pd.Series:
        """
        Calculate daily returns from price series.

        Args:
            prices: Series of daily prices (Close or Adj Close)

        Returns:
            Series of daily percentage returns
        """
        return prices.pct_change().dropna()

    @staticmethod
    def annualized_volatility(daily_returns: pd.Series) -> float:
        """
        Calculate annualized volatility from daily returns.

        Formula: volatility = std(daily_returns) * sqrt(252)

        Args:
            daily_returns: Series of daily percentage returns

        Returns:
            Annualized volatility as a percentage
        """
        if daily_returns.empty:
            return 0.0
        daily_std = daily_returns.std()
        annualized = daily_std * np.sqrt(MetricsCalculator.TRADING_DAYS_PER_YEAR)
        return annualized * 100  # Return as percentage

    @staticmethod
    def rolling_volatility(daily_returns: pd.Series, window: int = 30) -> pd.Series:
        """
        Calculate rolling volatility using a moving window.

        Args:
            daily_returns: Series of daily percentage returns
            window: Number of days for rolling window (default 30)

        Returns:
            Series of annualized rolling volatility percentages
        """
        rolling_std = daily_returns.rolling(window=window).std()
        annualized = rolling_std * np.sqrt(MetricsCalculator.TRADING_DAYS_PER_YEAR)
        return annualized * 100

    @staticmethod
    def beta(stock_returns: pd.Series, market_returns: pd.Series) -> float:
        """
        Calculate beta coefficient relative to market.

        Beta = Covariance(stock, market) / Variance(market)

        Beta > 1: More volatile than market
        Beta < 1: Less volatile than market
        Beta = 1: Moves with market
        Beta < 0: Inverse correlation (rare)

        Args:
            stock_returns: Series of stock daily returns
            market_returns: Series of market index daily returns

        Returns:
            Beta coefficient
        """
        # Align the series
        aligned = pd.DataFrame({"stock": stock_returns, "market": market_returns}).dropna()

        if aligned.empty or len(aligned) < 2:
            return 1.0  # Default to market if insufficient data

        covariance = aligned["stock"].cov(aligned["market"])
        market_variance = aligned["market"].var()

        if market_variance == 0:
            return 1.0

        return covariance / market_variance

    @staticmethod
    def sharpe_ratio(
        daily_returns: pd.Series, risk_free_rate: float = 0.02
    ) -> float:
        """
        Calculate Sharpe Ratio.

        Sharpe Ratio = (Return - Risk Free Rate) / Volatility

        Higher is better. Measures risk-adjusted return.

        Args:
            daily_returns: Series of daily percentage returns
            risk_free_rate: Annual risk-free rate (default 2%)

        Returns:
            Sharpe ratio
        """
        if daily_returns.empty:
            return 0.0

        annual_return = daily_returns.mean() * MetricsCalculator.TRADING_DAYS_PER_YEAR
        volatility = daily_returns.std() * np.sqrt(MetricsCalculator.TRADING_DAYS_PER_YEAR)

        if volatility == 0:
            return 0.0

        return (annual_return - risk_free_rate) / volatility

    @staticmethod
    def max_drawdown(prices: pd.Series) -> float:
        """
        Calculate Maximum Drawdown.

        Maximum Drawdown = (Trough - Peak) / Peak

        Measures worst peak-to-trough decline.

        Args:
            prices: Series of portfolio values or stock prices

        Returns:
            Maximum drawdown as a negative percentage
        """
        if prices.empty:
            return 0.0

        rolling_max = prices.cummax()
        drawdown = (prices - rolling_max) / rolling_max
        return drawdown.min() * 100  # Return as negative percentage

    @staticmethod
    def value_at_risk(
        daily_returns: pd.Series, confidence: float = 0.95
    ) -> float:
        """
        Calculate Value at Risk at specified confidence level.

        VaR_95 means: "With 95% confidence, daily losses will not exceed X%"
        Uses historical simulation method.

        Args:
            daily_returns: Series of daily percentage returns
            confidence: Confidence level (default 0.95)

        Returns:
            VaR as a percentage (usually negative)
        """
        if daily_returns.empty:
            return 0.0

        return np.percentile(daily_returns, (1 - confidence) * 100) * 100

    @staticmethod
    def total_return(start_value: float, end_value: float) -> float:
        """
        Calculate total return percentage.

        Args:
            start_value: Initial investment value
            end_value: Final investment value

        Returns:
            Total return as a percentage
        """
        if start_value == 0:
            return 0.0
        return ((end_value - start_value) / start_value) * 100

    @staticmethod
    def annualized_return(
        total_return_pct: float, years: float
    ) -> float:
        """
        Calculate annualized return from total return.

        Args:
            total_return_pct: Total return percentage
            years: Number of years

        Returns:
            Annualized return as a percentage
        """
        if years <= 0:
            return 0.0

        total_return_decimal = total_return_pct / 100
        annualized = (1 + total_return_decimal) ** (1 / years) - 1
        return annualized * 100

    @staticmethod
    def volatility_category(volatility_pct: float) -> str:
        """
        Categorize volatility for UI display.

        Args:
            volatility_pct: Annualized volatility percentage

        Returns:
            Category string: 'low', 'medium', or 'high'
        """
        if volatility_pct < 15:
            return "low"
        elif volatility_pct < 30:
            return "medium"
        else:
            return "high"
