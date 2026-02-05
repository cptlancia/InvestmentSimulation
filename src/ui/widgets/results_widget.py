"""Displays simulation results with interactive charts."""

from datetime import date
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import pyqtgraph as pg
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.metrics import MetricsCalculator
from ...core.simulation import SimulationResult
from .timeline_slider import TimelineSlider


# Define colors for stocks
STOCK_COLORS = [
    '#2196F3',  # Blue
    '#4CAF50',  # Green
    '#FF9800',  # Orange
    '#9C27B0',  # Purple
    '#F44336',  # Red
    '#00BCD4',  # Cyan
    '#FFEB3B',  # Yellow
    '#795548',  # Brown
    '#607D8B',  # Blue Grey
    '#E91E63',  # Pink
]


class ResultsWidget(QWidget):
    """Displays simulation results with tabbed view."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._result: Optional[SimulationResult] = None
        self._stock_colors: Dict[str, str] = {}
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Summary statistics (always visible)
        self.summary_group = QGroupBox("Results Summary")
        summary_layout = QGridLayout(self.summary_group)

        # Row 1
        summary_layout.addWidget(QLabel("Total Invested:"), 0, 0)
        self.invested_label = QLabel("--")
        self.invested_label.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.invested_label, 0, 1)

        summary_layout.addWidget(QLabel("Final Value:"), 0, 2)
        self.final_value_label = QLabel("--")
        self.final_value_label.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.final_value_label, 0, 3)

        summary_layout.addWidget(QLabel("Total Return:"), 0, 4)
        self.return_label = QLabel("--")
        self.return_label.setStyleSheet("font-weight: bold;")
        summary_layout.addWidget(self.return_label, 0, 5)

        # Row 2
        summary_layout.addWidget(QLabel("Commissions Paid:"), 1, 0)
        self.commissions_label = QLabel("--")
        summary_layout.addWidget(self.commissions_label, 1, 1)

        summary_layout.addWidget(QLabel("Annualized Return:"), 1, 2)
        self.annualized_label = QLabel("--")
        summary_layout.addWidget(self.annualized_label, 1, 3)

        summary_layout.addWidget(QLabel("Max Drawdown:"), 1, 4)
        self.drawdown_label = QLabel("--")
        summary_layout.addWidget(self.drawdown_label, 1, 5)

        layout.addWidget(self.summary_group)

        # Tab widget for different views
        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)

        # Tab 1: Portfolio Overview (stacked area chart)
        self.overview_tab = self._create_overview_tab()
        self.tab_widget.addTab(self.overview_tab, "Portfolio Overview")

        # Tab 2: Individual Stocks
        self.stocks_tab = self._create_stocks_tab()
        self.tab_widget.addTab(self.stocks_tab, "Individual Stocks")

        # Timeline slider (shared)
        self.timeline_slider = TimelineSlider()
        self.timeline_slider.date_changed.connect(self._on_timeline_changed)
        layout.addWidget(self.timeline_slider)

    def _create_overview_tab(self) -> QWidget:
        """Create the Portfolio Overview tab with stacked area chart."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Stacked area chart
        self.overview_chart = pg.PlotWidget()
        self.overview_chart.setBackground('w')
        self.overview_chart.setLabel('left', 'Portfolio Value ($)')
        self.overview_chart.setLabel('bottom', 'Date')
        self.overview_chart.showGrid(x=True, y=True, alpha=0.3)
        self.overview_chart.setMinimumHeight(250)
        self.overview_chart.setMouseEnabled(x=True, y=True)

        self.overview_marker_line = None
        layout.addWidget(self.overview_chart)

        # Legend for stocks
        self.overview_legend_layout = QHBoxLayout()
        self.overview_legend_layout.addStretch()
        layout.addLayout(self.overview_legend_layout)

        return tab

    def _create_stocks_tab(self) -> QWidget:
        """Create the Individual Stocks tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Stock selector
        selector_layout = QHBoxLayout()
        selector_layout.addWidget(QLabel("Select Stock:"))
        self.stock_selector = QComboBox()
        self.stock_selector.setMinimumWidth(200)
        self.stock_selector.currentTextChanged.connect(self._on_stock_selected)
        selector_layout.addWidget(self.stock_selector)
        selector_layout.addStretch()
        layout.addLayout(selector_layout)

        # Stock stats
        self.stock_stats_group = QGroupBox("Stock Details")
        stats_layout = QGridLayout(self.stock_stats_group)

        stats_layout.addWidget(QLabel("Shares Held:"), 0, 0)
        self.shares_label = QLabel("--")
        stats_layout.addWidget(self.shares_label, 0, 1)

        stats_layout.addWidget(QLabel("Current Value:"), 0, 2)
        self.stock_value_label = QLabel("--")
        stats_layout.addWidget(self.stock_value_label, 0, 3)

        stats_layout.addWidget(QLabel("Amount Invested:"), 1, 0)
        self.stock_invested_label = QLabel("--")
        stats_layout.addWidget(self.stock_invested_label, 1, 1)

        stats_layout.addWidget(QLabel("Return:"), 1, 2)
        self.stock_return_label = QLabel("--")
        stats_layout.addWidget(self.stock_return_label, 1, 3)

        layout.addWidget(self.stock_stats_group)

        # Stock price chart
        self.stock_chart = pg.PlotWidget()
        self.stock_chart.setBackground('w')
        self.stock_chart.setLabel('left', 'Price ($)')
        self.stock_chart.setLabel('bottom', 'Date')
        self.stock_chart.showGrid(x=True, y=True, alpha=0.3)
        self.stock_chart.setMinimumHeight(200)
        self.stock_chart.setMouseEnabled(x=True, y=True)
        self.stock_marker_line = None
        layout.addWidget(self.stock_chart)

        # All stocks table
        self.stocks_table = QTableWidget()
        self.stocks_table.setColumnCount(6)
        self.stocks_table.setHorizontalHeaderLabels([
            "Ticker", "Shares", "Invested", "Current Value", "Return %", "% of Portfolio"
        ])
        self.stocks_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.stocks_table.setMinimumHeight(120)
        layout.addWidget(self.stocks_table)

        return tab

    def display_results(self, result: SimulationResult):
        """Display simulation results."""
        self._result = result

        # Assign colors to stocks
        tickers = list(result.per_stock_values.keys())
        self._stock_colors = {
            ticker: STOCK_COLORS[i % len(STOCK_COLORS)]
            for i, ticker in enumerate(tickers)
        }

        # Update summary labels
        self._update_summary(result)

        # Update Portfolio Overview tab
        self._update_overview_chart(result)

        # Update Individual Stocks tab
        self._update_stocks_tab(result)

        # Update timeline with invested_over_time data
        self.timeline_slider.set_data(result.dates, result.portfolio_values, result.invested_over_time)

    def _update_summary(self, result: SimulationResult):
        """Update the summary statistics."""
        self.invested_label.setText(f"${result.total_invested:,.2f}")
        self.final_value_label.setText(f"${result.final_value:,.2f}")

        # Color code return
        return_color = "green" if result.total_return_percent >= 0 else "red"
        return_sign = "+" if result.total_return_percent >= 0 else ""
        self.return_label.setText(f"{return_sign}{result.total_return_percent:.2f}%")
        self.return_label.setStyleSheet(f"font-weight: bold; color: {return_color};")

        self.commissions_label.setText(f"${result.total_commissions_paid:,.2f}")

        # Calculate annualized return
        if result.dates:
            years = (result.dates[-1] - result.dates[0]).days / 365.25
            if years > 0:
                annualized = MetricsCalculator.annualized_return(
                    result.total_return_percent, years
                )
                ann_sign = "+" if annualized >= 0 else ""
                self.annualized_label.setText(f"{ann_sign}{annualized:.2f}%")
            else:
                self.annualized_label.setText("--")

        # Calculate max drawdown
        if result.portfolio_values:
            values_series = pd.Series(result.portfolio_values)
            drawdown = MetricsCalculator.max_drawdown(values_series)
            self.drawdown_label.setText(f"{drawdown:.2f}%")
            self.drawdown_label.setStyleSheet("color: red;" if drawdown < -10 else "")

    def _update_overview_chart(self, result: SimulationResult):
        """Update the stacked area chart showing portfolio composition."""
        self.overview_chart.clear()

        if not result.dates or not result.portfolio_values:
            return

        # Convert dates to numeric
        date_nums = [pd.Timestamp(d).value / 1e9 for d in result.dates]

        # Get tickers and sort by final value (largest at bottom)
        tickers = list(result.per_stock_values.keys())
        if not tickers:
            return

        # Sort tickers by final value
        final_values = {t: result.per_stock_values[t][-1] if result.per_stock_values[t] else 0
                        for t in tickers}
        tickers = sorted(tickers, key=lambda t: final_values[t], reverse=True)

        # Create stacked areas
        cumulative = np.zeros(len(date_nums))

        for ticker in tickers:
            values = np.array(result.per_stock_values[ticker])
            color = self._stock_colors.get(ticker, '#2196F3')

            # Create fill between cumulative and cumulative + this stock
            y1 = cumulative.copy()
            y2 = cumulative + values

            # Plot as filled area
            fill = pg.FillBetweenItem(
                pg.PlotDataItem(date_nums, y1),
                pg.PlotDataItem(date_nums, y2),
                brush=pg.mkBrush(color + '80')  # Add alpha
            )
            self.overview_chart.addItem(fill)

            # Add line on top
            pen = pg.mkPen(color=color, width=1)
            self.overview_chart.plot(date_nums, y2, pen=pen)

            cumulative = y2

        # Add marker line
        self.overview_marker_line = pg.InfiniteLine(
            pos=date_nums[-1], angle=90,
            pen=pg.mkPen(color='#FF5722', width=2), movable=False
        )
        self.overview_chart.addItem(self.overview_marker_line)

        # Configure x-axis
        axis = self.overview_chart.getAxis('bottom')
        axis.setTicks([self._generate_date_ticks(result.dates, date_nums)])

        # Update legend
        self._update_overview_legend(tickers)

    def _update_overview_legend(self, tickers: List[str]):
        """Update the legend for the overview chart."""
        # Clear existing legend
        while self.overview_legend_layout.count() > 1:
            item = self.overview_legend_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Add new legend items
        for ticker in tickers:
            color = self._stock_colors.get(ticker, '#2196F3')
            indicator = QLabel("■")
            indicator.setStyleSheet(f"color: {color}; font-size: 16px;")
            self.overview_legend_layout.insertWidget(
                self.overview_legend_layout.count() - 1, indicator
            )
            label = QLabel(ticker)
            self.overview_legend_layout.insertWidget(
                self.overview_legend_layout.count() - 1, label
            )

    def _update_stocks_tab(self, result: SimulationResult):
        """Update the Individual Stocks tab."""
        tickers = list(result.per_stock_values.keys())

        # Update stock selector
        self.stock_selector.clear()
        self.stock_selector.addItems(tickers)

        # Update stocks table
        self.stocks_table.setRowCount(len(tickers))

        for row, ticker in enumerate(tickers):
            shares = result.per_stock_shares.get(ticker, 0)
            invested = result.per_stock_invested.get(ticker, 0)
            current_value = result.per_stock_values[ticker][-1] if result.per_stock_values[ticker] else 0
            return_pct = result.get_stock_return_percent(ticker)
            portfolio_pct = (current_value / result.final_value * 100) if result.final_value > 0 else 0

            self.stocks_table.setItem(row, 0, QTableWidgetItem(ticker))
            self.stocks_table.setItem(row, 1, QTableWidgetItem(f"{shares:.4f}"))
            self.stocks_table.setItem(row, 2, QTableWidgetItem(f"${invested:,.2f}"))
            self.stocks_table.setItem(row, 3, QTableWidgetItem(f"${current_value:,.2f}"))

            return_item = QTableWidgetItem(f"{return_pct:+.2f}%")
            return_item.setForeground(
                Qt.darkGreen if return_pct >= 0 else Qt.red
            )
            self.stocks_table.setItem(row, 4, return_item)

            self.stocks_table.setItem(row, 5, QTableWidgetItem(f"{portfolio_pct:.1f}%"))

        # Select first stock
        if tickers:
            self._on_stock_selected(tickers[0])

    def _on_stock_selected(self, ticker: str):
        """Handle stock selection in Individual Stocks tab."""
        if not self._result or not ticker:
            return

        result = self._result

        # Update stats
        shares = result.per_stock_shares.get(ticker, 0)
        invested = result.per_stock_invested.get(ticker, 0)
        current_value = result.per_stock_values.get(ticker, [0])[-1]
        return_pct = result.get_stock_return_percent(ticker)

        self.shares_label.setText(f"{shares:.4f}")
        self.stock_value_label.setText(f"${current_value:,.2f}")
        self.stock_invested_label.setText(f"${invested:,.2f}")

        return_color = "green" if return_pct >= 0 else "red"
        self.stock_return_label.setText(f"{return_pct:+.2f}%")
        self.stock_return_label.setStyleSheet(f"color: {return_color}; font-weight: bold;")

        # Update stock price chart
        self._update_stock_chart(ticker)

    def _update_stock_chart(self, ticker: str):
        """Update the individual stock price chart."""
        self.stock_chart.clear()

        if not self._result or ticker not in self._result.price_data:
            return

        result = self._result
        price_series = result.price_data[ticker]

        if price_series.empty:
            return

        # Convert to lists for plotting
        dates = list(price_series.index)
        prices = list(price_series.values)

        # Filter to simulation date range
        filtered_dates = []
        filtered_prices = []
        for d, p in zip(dates, prices):
            if result.dates and result.dates[0] <= d <= result.dates[-1]:
                filtered_dates.append(d)
                filtered_prices.append(p)

        if not filtered_dates:
            return

        date_nums = [pd.Timestamp(d).value / 1e9 for d in filtered_dates]

        # Plot price line
        color = self._stock_colors.get(ticker, '#2196F3')
        pen = pg.mkPen(color=color, width=2)
        self.stock_chart.plot(date_nums, filtered_prices, pen=pen)

        # Add marker line
        self.stock_marker_line = pg.InfiniteLine(
            pos=date_nums[-1], angle=90,
            pen=pg.mkPen(color='#FF5722', width=2), movable=False
        )
        self.stock_chart.addItem(self.stock_marker_line)

        # Configure x-axis
        axis = self.stock_chart.getAxis('bottom')
        axis.setTicks([self._generate_date_ticks(filtered_dates, date_nums)])

    def _generate_date_ticks(self, dates: List[date], date_nums: List[float]):
        """Generate tick labels for the x-axis."""
        if not dates:
            return []

        num_ticks = min(6, len(dates))
        step = max(1, len(dates) // num_ticks)

        ticks = []
        for i in range(0, len(dates), step):
            d = dates[i]
            if hasattr(d, 'strftime'):
                ticks.append((date_nums[i], d.strftime("%Y-%m")))
            else:
                ticks.append((date_nums[i], str(d)[:7]))

        if ticks and date_nums and ticks[-1][0] != date_nums[-1]:
            d = dates[-1]
            if hasattr(d, 'strftime'):
                ticks.append((date_nums[-1], d.strftime("%Y-%m")))
            else:
                ticks.append((date_nums[-1], str(d)[:7]))

        return ticks

    def _on_timeline_changed(self, selected_date: date, value: float):
        """Handle timeline slider movement."""
        if not self._result:
            return

        date_num = pd.Timestamp(selected_date).value / 1e9

        # Update overview chart marker
        if self.overview_marker_line:
            self.overview_marker_line.setPos(date_num)

        # Update stock chart marker
        if self.stock_marker_line:
            self.stock_marker_line.setPos(date_num)

    def clear(self):
        """Clear the results display."""
        self._result = None
        self._stock_colors = {}

        # Clear summary
        self.invested_label.setText("--")
        self.final_value_label.setText("--")
        self.return_label.setText("--")
        self.return_label.setStyleSheet("font-weight: bold;")
        self.commissions_label.setText("--")
        self.annualized_label.setText("--")
        self.drawdown_label.setText("--")
        self.drawdown_label.setStyleSheet("")

        # Clear charts
        self.overview_chart.clear()
        self.stock_chart.clear()
        self.overview_marker_line = None
        self.stock_marker_line = None

        # Clear stock selector and table
        self.stock_selector.clear()
        self.stocks_table.setRowCount(0)

        # Clear stock stats
        self.shares_label.setText("--")
        self.stock_value_label.setText("--")
        self.stock_invested_label.setText("--")
        self.stock_return_label.setText("--")
        self.stock_return_label.setStyleSheet("")

        # Clear timeline
        self.timeline_slider.clear()

        # Clear legend
        while self.overview_legend_layout.count() > 1:
            item = self.overview_legend_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
