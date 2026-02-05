"""Widget for managing portfolio composition."""

from typing import Dict, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.portfolio import Portfolio


class StockRowWidget(QWidget):
    """A single row showing a stock's allocation and metrics."""

    remove_requested = pyqtSignal(str)  # Emits ticker
    allocation_changed = pyqtSignal(str, float)  # Emits (ticker, new_percent)

    def __init__(self, ticker: str, name: str, allocation: float, parent=None):
        super().__init__(parent)
        self.ticker = ticker
        self.name = name
        self._setup_ui(allocation)

    def _setup_ui(self, allocation: float):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 2, 5, 2)

        # Ticker label
        self.ticker_label = QLabel(f"<b>{self.ticker}</b>")
        self.ticker_label.setFixedWidth(100)
        layout.addWidget(self.ticker_label)

        # Name label
        self.name_label = QLabel(self.name)
        self.name_label.setFixedWidth(150)
        self.name_label.setToolTip(self.name)
        layout.addWidget(self.name_label)

        # Allocation spinbox
        layout.addWidget(QLabel("Allocation:"))
        self.allocation_spin = QDoubleSpinBox()
        self.allocation_spin.setRange(0, 100)
        self.allocation_spin.setSuffix("%")
        self.allocation_spin.setDecimals(1)
        self.allocation_spin.setValue(allocation)
        self.allocation_spin.valueChanged.connect(self._on_allocation_changed)
        layout.addWidget(self.allocation_spin)

        # Volatility label
        self.volatility_label = QLabel("Vol: --")
        self.volatility_label.setFixedWidth(80)
        layout.addWidget(self.volatility_label)

        # Beta label
        self.beta_label = QLabel("Beta: --")
        self.beta_label.setFixedWidth(70)
        layout.addWidget(self.beta_label)

        # Remove button
        self.remove_button = QPushButton("Remove")
        self.remove_button.clicked.connect(self._on_remove_clicked)
        layout.addWidget(self.remove_button)

    def _on_allocation_changed(self, value: float):
        self.allocation_changed.emit(self.ticker, value)

    def _on_remove_clicked(self):
        self.remove_requested.emit(self.ticker)

    def set_metrics(self, volatility: Optional[float], beta: Optional[float]):
        """Update the displayed metrics."""
        if volatility is not None:
            vol_text = f"Vol: {volatility:.1f}%"
            self.volatility_label.setText(vol_text)

            # Color code volatility
            if volatility < 15:
                color = "green"
            elif volatility < 30:
                color = "orange"
            else:
                color = "red"
            self.volatility_label.setStyleSheet(f"color: {color};")
        else:
            self.volatility_label.setText("Vol: --")
            self.volatility_label.setStyleSheet("")

        if beta is not None:
            self.beta_label.setText(f"Beta: {beta:.2f}")
        else:
            self.beta_label.setText("Beta: --")

    def get_allocation(self) -> float:
        return self.allocation_spin.value()


class PortfolioWidget(QWidget):
    """Widget for managing portfolio composition."""

    portfolio_changed = pyqtSignal()  # Emitted when stocks or allocations change

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stock_rows: Dict[str, StockRowWidget] = {}
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Header
        header = QLabel("<b>Portfolio Composition</b>")
        layout.addWidget(header)

        # Scroll area for stock rows
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setMinimumHeight(150)

        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setAlignment(Qt.AlignTop)
        self.rows_layout.setSpacing(2)
        scroll.setWidget(self.rows_container)

        layout.addWidget(scroll)

        # Allocation summary
        summary_layout = QHBoxLayout()

        self.total_label = QLabel("Total: 0%")
        summary_layout.addWidget(self.total_label)

        self.status_label = QLabel("")
        summary_layout.addWidget(self.status_label)

        summary_layout.addStretch()
        layout.addLayout(summary_layout)

    def add_stock(self, ticker: str, name: str, allocation: float = 0.0) -> bool:
        """
        Add a stock to the portfolio widget.

        Returns:
            True if added, False if already exists
        """
        if ticker in self._stock_rows:
            return False

        row = StockRowWidget(ticker, name, allocation)
        row.remove_requested.connect(self._on_remove_stock)
        row.allocation_changed.connect(self._on_allocation_changed)

        self._stock_rows[ticker] = row
        self.rows_layout.addWidget(row)

        self._update_summary()
        self.portfolio_changed.emit()
        return True

    def remove_stock(self, ticker: str):
        """Remove a stock from the portfolio widget."""
        if ticker in self._stock_rows:
            row = self._stock_rows.pop(ticker)
            self.rows_layout.removeWidget(row)
            row.deleteLater()
            self._update_summary()
            self.portfolio_changed.emit()

    def _on_remove_stock(self, ticker: str):
        self.remove_stock(ticker)

    def _on_allocation_changed(self, ticker: str, value: float):
        self._update_summary()
        self.portfolio_changed.emit()

    def _update_summary(self):
        """Update the total allocation display."""
        total = sum(row.get_allocation() for row in self._stock_rows.values())
        self.total_label.setText(f"Total: {total:.1f}%")

        if abs(total - 100.0) < 0.1:
            self.status_label.setText("Valid")
            self.status_label.setStyleSheet("color: green; font-weight: bold;")
        elif total < 100:
            diff = 100 - total
            self.status_label.setText(f"Need {diff:.1f}% more")
            self.status_label.setStyleSheet("color: orange;")
        else:
            diff = total - 100
            self.status_label.setText(f"{diff:.1f}% over")
            self.status_label.setStyleSheet("color: red;")

    def set_stock_metrics(
        self, ticker: str, volatility: Optional[float], beta: Optional[float]
    ):
        """Update metrics display for a stock."""
        if ticker in self._stock_rows:
            self._stock_rows[ticker].set_metrics(volatility, beta)

    def get_portfolio(self) -> Portfolio:
        """Build and return a Portfolio object from current state."""
        portfolio = Portfolio()
        for ticker, row in self._stock_rows.items():
            portfolio.add_stock(ticker, row.name, row.get_allocation())
        return portfolio

    def get_tickers(self):
        """Return list of tickers in the portfolio."""
        return list(self._stock_rows.keys())

    def is_valid(self) -> bool:
        """Check if allocations sum to 100%."""
        if not self._stock_rows:
            return False
        total = sum(row.get_allocation() for row in self._stock_rows.values())
        return abs(total - 100.0) < 0.1

    def clear(self):
        """Remove all stocks."""
        for ticker in list(self._stock_rows.keys()):
            self.remove_stock(ticker)
