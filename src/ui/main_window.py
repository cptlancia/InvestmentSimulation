"""Main application window."""

from typing import Dict, Optional

import pandas as pd
from PyQt5.QtCore import Qt, QThread
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from ..core.portfolio import Portfolio
from ..data.ticker_search import TickerSearcher
from .widgets.parameters_widget import ParametersWidget
from .widgets.portfolio_widget import PortfolioWidget
from .widgets.results_widget import ResultsWidget
from .widgets.ticker_input import TickerInputWidget
from .workers.data_worker import DataFetchWorker, MetricsWorker, TickerRefreshWorker
from .workers.simulation_worker import SimulationWorker


class MainWindow(QMainWindow):
    """Main application window containing all widgets."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Investment Portfolio Simulator")
        self.setMinimumSize(1000, 700)

        # Initialize data
        self.ticker_searcher = TickerSearcher()
        self._stock_data: Dict[str, pd.DataFrame] = {}

        # Worker threads
        self._data_thread: Optional[QThread] = None
        self._data_worker: Optional[DataFetchWorker] = None
        self._refresh_thread: Optional[QThread] = None
        self._refresh_worker: Optional[TickerRefreshWorker] = None
        self._metrics_thread: Optional[QThread] = None
        self._metrics_worker: Optional[MetricsWorker] = None
        self._sim_thread: Optional[QThread] = None
        self._sim_worker: Optional[SimulationWorker] = None

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """Set up the user interface."""
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)

        # Splitter for left (inputs) and right (results)
        splitter = QSplitter(Qt.Horizontal)

        # Left panel - inputs
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)

        # Ticker input
        self.ticker_input = TickerInputWidget(self.ticker_searcher)
        left_layout.addWidget(self.ticker_input)

        # Portfolio widget
        self.portfolio_widget = PortfolioWidget()
        left_layout.addWidget(self.portfolio_widget)

        # Parameters widget
        self.parameters_widget = ParametersWidget()
        left_layout.addWidget(self.parameters_widget)

        # Buttons
        button_layout = QHBoxLayout()

        self.run_button = QPushButton("Run Simulation")
        self.run_button.setStyleSheet(
            "QPushButton { background-color: #4CAF50; color: white; "
            "font-weight: bold; padding: 10px; }"
            "QPushButton:hover { background-color: #45a049; }"
            "QPushButton:disabled { background-color: #cccccc; }"
        )
        button_layout.addWidget(self.run_button)

        self.clear_button = QPushButton("Clear Results")
        button_layout.addWidget(self.clear_button)

        left_layout.addLayout(button_layout)

        splitter.addWidget(left_panel)

        # Right panel - results
        self.results_widget = ResultsWidget()
        splitter.addWidget(self.results_widget)

        # Set initial splitter sizes (40% left, 60% right)
        splitter.setSizes([400, 600])

        main_layout.addWidget(splitter)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(200)
        self.progress_bar.hide()
        self.status_bar.addPermanentWidget(self.progress_bar)

        self.status_bar.showMessage("Ready")

    def _connect_signals(self):
        """Connect widget signals to slots."""
        self.ticker_input.ticker_validated.connect(self._on_ticker_validated)
        self.ticker_input.refresh_requested.connect(self._on_refresh_tickers)

        self.run_button.clicked.connect(self._on_run_simulation)
        self.clear_button.clicked.connect(self._on_clear_results)

    def _on_ticker_validated(self, ticker: str, name: str):
        """Handle validated ticker from input."""
        if ticker in self.portfolio_widget.get_tickers():
            self.status_bar.showMessage(f"{ticker} is already in portfolio", 3000)
            return

        # Add to portfolio widget (ticker has been validated)
        if self.portfolio_widget.add_stock(ticker, name, 0):
            self.status_bar.showMessage(f"Added {ticker} - {name}", 2000)

    def _on_refresh_tickers(self):
        """Handle ticker list refresh request."""
        self.ticker_input.set_refreshing(True)
        self.status_bar.showMessage("Refreshing ticker list...")

        # Create worker and thread
        self._refresh_thread = QThread()
        self._refresh_worker = TickerRefreshWorker(self.ticker_searcher)
        self._refresh_worker.moveToThread(self._refresh_thread)

        # Connect signals
        self._refresh_thread.started.connect(self._refresh_worker.run)
        self._refresh_worker.finished.connect(self._on_refresh_finished)
        self._refresh_worker.error.connect(self._on_refresh_error)
        self._refresh_worker.progress.connect(self._on_refresh_progress)
        self._refresh_worker.finished.connect(self._refresh_thread.quit)
        self._refresh_worker.error.connect(self._refresh_thread.quit)

        self._refresh_thread.start()

    def _on_refresh_finished(self, count: int):
        """Handle ticker refresh completion."""
        self.ticker_input.set_refreshing(False)
        self.status_bar.showMessage(f"Loaded {count} tickers", 5000)

    def _on_refresh_error(self, error: str):
        """Handle ticker refresh error."""
        self.ticker_input.set_refreshing(False)
        self.status_bar.showMessage(error, 5000)
        QMessageBox.warning(self, "Refresh Error", error)

    def _on_refresh_progress(self, current: int, total: int, message: str):
        """Handle ticker refresh progress."""
        self.status_bar.showMessage(message)

    def _on_run_simulation(self):
        """Run the investment simulation."""
        # Validate portfolio
        if not self.portfolio_widget.is_valid():
            QMessageBox.warning(
                self,
                "Invalid Portfolio",
                "Portfolio allocations must sum to 100%"
            )
            return

        # Validate parameters
        is_valid, errors = self.parameters_widget.validate()
        if not is_valid:
            QMessageBox.warning(
                self,
                "Invalid Parameters",
                "\n".join(errors)
            )
            return

        # Get parameters
        params = self.parameters_widget.get_parameters()
        tickers = self.portfolio_widget.get_tickers()

        if not tickers:
            QMessageBox.warning(self, "No Stocks", "Please add stocks to portfolio")
            return

        # Disable UI during processing
        self._set_ui_enabled(False)
        self.progress_bar.show()
        self.progress_bar.setValue(0)
        self.status_bar.showMessage("Fetching stock data...")

        # Start data fetching
        self._data_thread = QThread()
        self._data_worker = DataFetchWorker(tickers, params.start_date, params.end_date)
        self._data_worker.moveToThread(self._data_thread)

        self._data_thread.started.connect(self._data_worker.run)
        self._data_worker.finished.connect(self._on_data_fetched)
        self._data_worker.error.connect(self._on_data_error)
        self._data_worker.progress.connect(self._on_data_progress)
        self._data_worker.finished.connect(self._data_thread.quit)
        self._data_worker.error.connect(self._data_thread.quit)

        self._data_thread.start()

    def _on_data_fetched(self, data: Dict[str, pd.DataFrame]):
        """Handle completion of data fetching."""
        self._stock_data = data
        self.status_bar.showMessage("Data fetched. Calculating metrics...")

        # Update portfolio with data
        portfolio = self.portfolio_widget.get_portfolio()
        for ticker, df in data.items():
            portfolio.set_stock_data(ticker, df)

        # Calculate metrics in background
        self._metrics_thread = QThread()
        self._metrics_worker = MetricsWorker(data)
        self._metrics_worker.moveToThread(self._metrics_thread)

        self._metrics_thread.started.connect(self._metrics_worker.run)
        self._metrics_worker.finished.connect(self._on_metrics_calculated)
        self._metrics_worker.error.connect(self._on_metrics_error)
        self._metrics_worker.finished.connect(self._metrics_thread.quit)
        self._metrics_worker.error.connect(self._metrics_thread.quit)

        self._metrics_thread.start()

    def _on_metrics_calculated(self, metrics: Dict):
        """Handle completion of metrics calculation."""
        # Update UI with metrics
        for ticker, data in metrics.items():
            self.portfolio_widget.set_stock_metrics(
                ticker,
                data.get("volatility"),
                data.get("beta")
            )

        # Now run simulation
        self.status_bar.showMessage("Running simulation...")
        self.progress_bar.setValue(75)

        # Build portfolio with data
        portfolio = self.portfolio_widget.get_portfolio()
        for ticker, df in self._stock_data.items():
            portfolio.set_stock_data(ticker, df)

        params = self.parameters_widget.get_parameters()

        self._sim_thread = QThread()
        self._sim_worker = SimulationWorker(portfolio, params)
        self._sim_worker.moveToThread(self._sim_thread)

        self._sim_thread.started.connect(self._sim_worker.run)
        self._sim_worker.finished.connect(self._on_simulation_finished)
        self._sim_worker.error.connect(self._on_simulation_error)
        self._sim_worker.finished.connect(self._sim_thread.quit)
        self._sim_worker.error.connect(self._sim_thread.quit)

        self._sim_thread.start()

    def _on_metrics_error(self, error: str):
        """Handle metrics calculation error."""
        # Continue anyway, metrics are optional
        self.status_bar.showMessage("Warning: Could not calculate all metrics")
        self._on_metrics_calculated({})

    def _on_simulation_finished(self, result):
        """Handle simulation completion."""
        self.progress_bar.setValue(100)
        self.results_widget.display_results(result)
        self._set_ui_enabled(True)
        self.progress_bar.hide()
        self.status_bar.showMessage("Simulation complete", 5000)

    def _on_simulation_error(self, error: str):
        """Handle simulation error."""
        self._set_ui_enabled(True)
        self.progress_bar.hide()
        self.status_bar.showMessage(error, 5000)
        QMessageBox.critical(self, "Simulation Error", error)

    def _on_data_error(self, error: str):
        """Handle data fetching error."""
        self._set_ui_enabled(True)
        self.progress_bar.hide()
        self.status_bar.showMessage(error, 5000)
        QMessageBox.critical(self, "Data Error", error)

    def _on_data_progress(self, percent: int, message: str):
        """Handle data fetching progress."""
        self.progress_bar.setValue(percent)
        self.status_bar.showMessage(message)

    def _on_clear_results(self):
        """Clear the results display."""
        self.results_widget.clear()
        self._stock_data.clear()
        self.status_bar.showMessage("Results cleared", 2000)

    def _set_ui_enabled(self, enabled: bool):
        """Enable or disable UI during processing."""
        self.ticker_input.set_enabled(enabled)
        self.parameters_widget.set_enabled(enabled)
        self.run_button.setEnabled(enabled)
        self.clear_button.setEnabled(enabled)

    def closeEvent(self, event):
        """Handle window close."""
        # Cancel any running workers
        for worker in [self._data_worker, self._refresh_worker,
                       self._metrics_worker, self._sim_worker]:
            if worker:
                worker.cancel()

        # Wait for threads to finish
        for thread in [self._data_thread, self._refresh_thread,
                       self._metrics_thread, self._sim_thread]:
            if thread and thread.isRunning():
                thread.quit()
                thread.wait(1000)

        event.accept()
