"""Custom widget with autocomplete for stock ticker entry."""

import re
from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QCompleter,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...data.ticker_search import TickerSearcher
from ..workers.data_worker import TickerValidationWorker, TickerSearchWorker


def convert_to_yahoo_format(ticker: str) -> str:
    """
    Convert various ticker formats to Yahoo Finance format.

    Examples:
        STO:SOLT -> SOLT.ST
        STO:VOLV B -> VOLV-B.ST
        VOLV B -> VOLV-B.ST (if looks like Swedish)
        AAPL -> AAPL (unchanged)
    """
    ticker = ticker.strip()

    # Handle Avanza/Bloomberg format: STO:TICKER
    if ticker.upper().startswith("STO:"):
        ticker = ticker[4:].strip()  # Remove STO: prefix
        # Replace spaces with hyphens for share classes (e.g., "VOLV B" -> "VOLV-B")
        ticker = ticker.replace(" ", "-")
        if not ticker.upper().endswith(".ST"):
            ticker = f"{ticker}.ST"
        return ticker.upper()

    # Handle space-separated share classes for Swedish stocks
    # e.g., "VOLV B" -> "VOLV-B" (will add .ST during validation if needed)
    if " " in ticker and len(ticker.split()) == 2:
        parts = ticker.split()
        if len(parts[1]) == 1 and parts[1].upper() in "AB":  # Share class A or B
            ticker = f"{parts[0]}-{parts[1]}"

    return ticker.upper()


class TickerInputWidget(QWidget):
    """Widget for entering stock tickers with autocomplete and live validation."""

    ticker_validated = pyqtSignal(str, str)  # Emits (ticker, name) after validation
    refresh_requested = pyqtSignal()

    def __init__(self, ticker_searcher: TickerSearcher, parent=None):
        super().__init__(parent)
        self.ticker_searcher = ticker_searcher
        self._validation_thread = None
        self._validation_worker = None
        self._search_thread = None
        self._search_worker = None
        self._search_timer = QTimer()
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self._do_live_search)
        self._setup_ui()
        self._update_completer()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # Input row
        input_layout = QHBoxLayout()

        # Ticker input field
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Enter ticker or company name (e.g., AAPL, STO:SOLT, Apple)")
        self.input_field.returnPressed.connect(self._on_enter_pressed)
        self.input_field.textChanged.connect(self._on_text_changed)
        input_layout.addWidget(self.input_field)

        # Add button
        self.add_button = QPushButton("Add")
        self.add_button.clicked.connect(self._on_add_clicked)
        input_layout.addWidget(self.add_button)

        # Status label for validation feedback
        self.status_label = QLabel("")
        self.status_label.setFixedWidth(180)
        input_layout.addWidget(self.status_label)

        # Refresh button
        self.refresh_button = QPushButton("Refresh List")
        self.refresh_button.setToolTip("Download fresh ticker list from internet")
        self.refresh_button.clicked.connect(self._on_refresh_clicked)
        input_layout.addWidget(self.refresh_button)

        main_layout.addLayout(input_layout)

        # Search results list (hidden by default)
        self.results_list = QListWidget()
        self.results_list.setMaximumHeight(150)
        self.results_list.hide()
        self.results_list.itemClicked.connect(self._on_result_clicked)
        self.results_list.itemDoubleClicked.connect(self._on_result_double_clicked)
        main_layout.addWidget(self.results_list)

    def _update_completer(self):
        """Set up or update the autocomplete completer."""
        # Create list of display strings for completer
        suggestions = []
        self._suggestion_map = {}  # Map display text to (ticker, name)

        for ticker in self.ticker_searcher.tickers:
            display = ticker.display_text()
            suggestions.append(display)
            self._suggestion_map[display] = (ticker.symbol, ticker.name)

            # Also map by name alone for easier searching
            self._suggestion_map[ticker.name.lower()] = (ticker.symbol, ticker.name)

        completer = QCompleter(suggestions)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setMaxVisibleItems(10)
        self.input_field.setCompleter(completer)

    def _on_text_changed(self, text: str):
        """Handle text input changes - trigger live search."""
        text = text.strip()

        if len(text) < 2:
            self.results_list.hide()
            self._cancel_search()
            return

        # Debounce search - wait 500ms after typing stops
        self._search_timer.stop()
        self._search_timer.start(500)

    def _do_live_search(self):
        """Perform live search after debounce."""
        text = self.input_field.text().strip()
        if len(text) < 2:
            return

        # First search local list
        local_results = self._search_local(text)

        # Show local results immediately
        self._display_search_results(local_results, is_searching=True)

        # Then search yfinance in background
        self._start_remote_search(text)

    def _search_local(self, query: str):
        """Search the local ticker list."""
        results = []
        query_lower = query.lower()
        query_upper = query.upper()

        for ticker_obj in self.ticker_searcher.tickers:
            # Match by symbol
            if query_upper in ticker_obj.symbol.upper():
                results.append((ticker_obj.symbol, ticker_obj.name))
            # Match by name
            elif query_lower in ticker_obj.name.lower():
                results.append((ticker_obj.symbol, ticker_obj.name))

        # Limit to 10 results
        return results[:10]

    def _start_remote_search(self, query: str):
        """Start remote yfinance search."""
        self._cancel_search()

        # Convert query to Yahoo format if needed
        converted = convert_to_yahoo_format(query)

        self._search_thread = QThread()
        self._search_worker = TickerSearchWorker(converted)
        self._search_worker.moveToThread(self._search_thread)

        self._search_thread.started.connect(self._search_worker.run)
        self._search_worker.results.connect(self._on_search_results)
        self._search_worker.results.connect(self._search_thread.quit)

        self._search_thread.start()

    def _cancel_search(self):
        """Cancel any ongoing search."""
        if self._search_thread and self._search_thread.isRunning():
            self._search_worker.cancel()
            self._search_thread.quit()
            self._search_thread.wait(500)

    def _on_search_results(self, results):
        """Handle search results from yfinance."""
        if not results:
            return

        # Merge with existing results
        current_items = []
        for i in range(self.results_list.count()):
            item = self.results_list.item(i)
            if item and not item.text().startswith("Searching"):
                data = item.data(Qt.UserRole)
                if data:
                    current_items.append(data)

        # Add new results, avoiding duplicates
        for ticker, name in results:
            if (ticker, name) not in current_items:
                current_items.append((ticker, name))

        self._display_search_results(current_items, is_searching=False)

    def _display_search_results(self, results, is_searching=False):
        """Display search results in the list."""
        self.results_list.clear()

        if not results and not is_searching:
            self.results_list.hide()
            return

        for ticker, name in results:
            item = QListWidgetItem(f"{ticker} - {name}")
            item.setData(Qt.UserRole, (ticker, name))
            self.results_list.addItem(item)

        if is_searching:
            searching_item = QListWidgetItem("Searching online...")
            searching_item.setFlags(searching_item.flags() & ~Qt.ItemIsSelectable)
            searching_item.setForeground(Qt.gray)
            self.results_list.addItem(searching_item)

        self.results_list.show()

    def _on_result_clicked(self, item: QListWidgetItem):
        """Handle click on search result."""
        data = item.data(Qt.UserRole)
        if data:
            ticker, name = data
            self.input_field.setText(f"{ticker} - {name}")

    def _on_result_double_clicked(self, item: QListWidgetItem):
        """Handle double-click on search result - add directly."""
        data = item.data(Qt.UserRole)
        if data:
            ticker, name = data
            self.results_list.hide()
            self._start_validation(ticker)

    def _on_enter_pressed(self):
        """Handle Enter key press."""
        # If results list is visible and has selection, use that
        if self.results_list.isVisible() and self.results_list.currentItem():
            item = self.results_list.currentItem()
            data = item.data(Qt.UserRole)
            if data:
                ticker, _ = data
                self.results_list.hide()
                self._start_validation(ticker)
                return

        self._on_add_clicked()

    def _on_add_clicked(self):
        """Handle Add button click - starts validation."""
        text = self.input_field.text().strip()
        if not text:
            return

        self.results_list.hide()

        # Convert to Yahoo format
        converted = convert_to_yahoo_format(text)

        # Check if it matches a suggestion exactly
        if text in self._suggestion_map:
            ticker, _ = self._suggestion_map[text]
        else:
            # Try to extract ticker from "TICKER - Name" format
            if " - " in text:
                ticker = text.split(" - ")[0].strip()
                ticker = convert_to_yahoo_format(ticker)
            else:
                # Try to find by ticker symbol in known list
                ticker = converted
                for display, (t, _) in self._suggestion_map.items():
                    if t.upper() == converted:
                        ticker = t
                        break

        # Start validation
        self._start_validation(ticker)

    def _start_validation(self, ticker: str):
        """Start validating the ticker in background."""
        # Cancel any existing validation
        if self._validation_thread and self._validation_thread.isRunning():
            self._validation_worker.cancel()
            self._validation_thread.quit()
            self._validation_thread.wait(500)

        # Update UI for validating state
        self.add_button.setEnabled(False)
        self.input_field.setEnabled(False)
        self.status_label.setText(f"Validating {ticker}...")
        self.status_label.setStyleSheet("color: gray;")

        # Create worker and thread
        self._validation_thread = QThread()
        self._validation_worker = TickerValidationWorker(ticker)
        self._validation_worker.moveToThread(self._validation_thread)

        # Connect signals
        self._validation_thread.started.connect(self._validation_worker.run)
        self._validation_worker.valid.connect(self._on_validation_result)
        self._validation_worker.valid.connect(self._validation_thread.quit)

        self._validation_thread.start()

    def _on_validation_result(self, ticker: str, name: str, is_valid: bool):
        """Handle validation result."""
        self.add_button.setEnabled(True)
        self.input_field.setEnabled(True)

        if is_valid:
            self.status_label.setText(f"Added: {ticker}")
            self.status_label.setStyleSheet("color: green;")
            self.ticker_validated.emit(ticker, name)
            self.input_field.clear()
        else:
            self.status_label.setText(f"Not found: {ticker}")
            self.status_label.setStyleSheet("color: red;")

    def _on_refresh_clicked(self):
        """Handle Refresh button click."""
        self.refresh_requested.emit()

    def set_refreshing(self, is_refreshing: bool):
        """Update UI state during refresh."""
        self.refresh_button.setEnabled(not is_refreshing)
        if is_refreshing:
            self.refresh_button.setText("Refreshing...")
        else:
            self.refresh_button.setText("Refresh List")
            self._update_completer()

    def set_enabled(self, enabled: bool):
        """Enable or disable the widget."""
        self.input_field.setEnabled(enabled)
        self.add_button.setEnabled(enabled)
        self.refresh_button.setEnabled(enabled)

    def clear_status(self):
        """Clear the status label."""
        self.status_label.setText("")
        self.status_label.setStyleSheet("")
