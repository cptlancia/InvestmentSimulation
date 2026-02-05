"""Slider to navigate through simulation timeline."""

from datetime import date
from typing import List, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSlider,
    QVBoxLayout,
    QWidget,
)


class TimelineSlider(QWidget):
    """Slider to navigate through simulation timeline."""

    date_changed = pyqtSignal(date, float)  # Emits (date, value)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dates: List[date] = []
        self._values: List[float] = []
        self._invested: List[float] = []  # Track invested amounts over time
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Slider
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setMinimum(0)
        self.slider.setMaximum(0)
        self.slider.valueChanged.connect(self._on_slider_changed)
        layout.addWidget(self.slider)

        # Labels row
        labels_layout = QHBoxLayout()

        self.start_label = QLabel("")
        labels_layout.addWidget(self.start_label)

        labels_layout.addStretch()

        self.current_label = QLabel("")
        self.current_label.setAlignment(Qt.AlignCenter)
        self.current_label.setStyleSheet("font-weight: bold;")
        labels_layout.addWidget(self.current_label)

        labels_layout.addStretch()

        self.end_label = QLabel("")
        self.end_label.setAlignment(Qt.AlignRight)
        labels_layout.addWidget(self.end_label)

        layout.addLayout(labels_layout)

        # Values display - two columns
        values_layout = QHBoxLayout()

        # Portfolio value
        self.value_label = QLabel("")
        self.value_label.setAlignment(Qt.AlignCenter)
        self.value_label.setStyleSheet("font-size: 14px;")
        values_layout.addWidget(self.value_label)

        # Invested amount
        self.invested_label = QLabel("")
        self.invested_label.setAlignment(Qt.AlignCenter)
        self.invested_label.setStyleSheet("font-size: 14px; color: #666;")
        values_layout.addWidget(self.invested_label)

        # Gain/Loss
        self.gain_label = QLabel("")
        self.gain_label.setAlignment(Qt.AlignCenter)
        self.gain_label.setStyleSheet("font-size: 14px;")
        values_layout.addWidget(self.gain_label)

        layout.addLayout(values_layout)

    def set_data(self, dates: List[date], values: List[float], invested: Optional[List[float]] = None):
        """
        Set the timeline data.

        Args:
            dates: List of dates
            values: List of portfolio values corresponding to dates
            invested: List of total invested amounts at each date (optional)
        """
        self._dates = dates
        self._values = values
        self._invested = invested if invested else []

        if not dates:
            self.slider.setMaximum(0)
            self.start_label.setText("")
            self.end_label.setText("")
            self.current_label.setText("")
            self.value_label.setText("")
            self.invested_label.setText("")
            self.gain_label.setText("")
            return

        self.slider.setMaximum(len(dates) - 1)
        self.slider.setValue(len(dates) - 1)  # Start at end

        self.start_label.setText(dates[0].strftime("%Y-%m-%d"))
        self.end_label.setText(dates[-1].strftime("%Y-%m-%d"))

        self._update_display()

    def _on_slider_changed(self, index: int):
        self._update_display()

        if 0 <= index < len(self._dates):
            self.date_changed.emit(self._dates[index], self._values[index])

    def _update_display(self):
        """Update the labels based on current slider position."""
        index = self.slider.value()

        if 0 <= index < len(self._dates):
            current_date = self._dates[index]
            current_value = self._values[index]

            self.current_label.setText(f"Date: {current_date.strftime('%Y-%m-%d')}")
            self.value_label.setText(f"Portfolio Value: ${current_value:,.2f}")

            # Show invested amount if available
            if self._invested and index < len(self._invested):
                invested = self._invested[index]
                self.invested_label.setText(f"Total Invested: ${invested:,.2f}")

                # Calculate and show gain/loss
                gain = current_value - invested
                gain_pct = ((current_value - invested) / invested * 100) if invested > 0 else 0
                gain_color = "green" if gain >= 0 else "red"
                gain_sign = "+" if gain >= 0 else ""
                self.gain_label.setText(f"Gain: {gain_sign}${gain:,.2f} ({gain_sign}{gain_pct:.1f}%)")
                self.gain_label.setStyleSheet(f"font-size: 14px; color: {gain_color}; font-weight: bold;")
            else:
                self.invested_label.setText("")
                self.gain_label.setText("")
        else:
            self.current_label.setText("")
            self.value_label.setText("")
            self.invested_label.setText("")
            self.gain_label.setText("")

    def current_date(self) -> Optional[date]:
        """Get currently selected date."""
        index = self.slider.value()
        if 0 <= index < len(self._dates):
            return self._dates[index]
        return None

    def current_index(self) -> int:
        """Get current slider index."""
        return self.slider.value()

    def set_index(self, index: int):
        """Set slider to specific index."""
        if 0 <= index < len(self._dates):
            self.slider.setValue(index)

    def clear(self):
        """Clear the timeline."""
        self._dates = []
        self._values = []
        self._invested = []
        self.slider.setMaximum(0)
        self.start_label.setText("")
        self.end_label.setText("")
        self.current_label.setText("")
        self.value_label.setText("")
        self.invested_label.setText("")
        self.gain_label.setText("")
