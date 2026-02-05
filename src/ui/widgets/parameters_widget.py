"""Form for investment parameters input."""

from datetime import date, timedelta
from typing import List, Tuple

from PyQt5.QtCore import pyqtSignal, QDate
from PyQt5.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ...core.simulation import InvestmentFrequency, SimulationParameters


class ParametersWidget(QWidget):
    """Form for investment parameters input."""

    parameters_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Investment amounts group
        amounts_group = QGroupBox("Investment Amounts")
        amounts_layout = QFormLayout(amounts_group)

        self.initial_spin = QDoubleSpinBox()
        self.initial_spin.setRange(0, 10_000_000)
        self.initial_spin.setDecimals(2)
        self.initial_spin.setValue(10000)
        self.initial_spin.setPrefix("$ ")
        self.initial_spin.valueChanged.connect(self._on_changed)
        amounts_layout.addRow("Initial Investment:", self.initial_spin)

        self.periodic_spin = QDoubleSpinBox()
        self.periodic_spin.setRange(0, 1_000_000)
        self.periodic_spin.setDecimals(2)
        self.periodic_spin.setValue(500)
        self.periodic_spin.setPrefix("$ ")
        self.periodic_spin.valueChanged.connect(self._on_changed)
        amounts_layout.addRow("Periodic Investment:", self.periodic_spin)

        self.frequency_combo = QComboBox()
        for freq in InvestmentFrequency:
            self.frequency_combo.addItem(freq.value, freq)
        self.frequency_combo.setCurrentText(InvestmentFrequency.MONTHLY.value)
        self.frequency_combo.currentIndexChanged.connect(self._on_changed)
        amounts_layout.addRow("Frequency:", self.frequency_combo)

        layout.addWidget(amounts_group)

        # Commission group
        commission_group = QGroupBox("Courtage / Commission")
        commission_layout = QFormLayout(commission_group)

        self.commission_fixed_spin = QDoubleSpinBox()
        self.commission_fixed_spin.setRange(0, 1000)
        self.commission_fixed_spin.setDecimals(2)
        self.commission_fixed_spin.setValue(0)
        self.commission_fixed_spin.setPrefix("$ ")
        self.commission_fixed_spin.valueChanged.connect(self._on_changed)
        commission_layout.addRow("Fixed Fee (per trade):", self.commission_fixed_spin)

        self.commission_percent_spin = QDoubleSpinBox()
        self.commission_percent_spin.setRange(0, 10)
        self.commission_percent_spin.setDecimals(3)
        self.commission_percent_spin.setValue(0.15)
        self.commission_percent_spin.setSuffix(" %")
        self.commission_percent_spin.valueChanged.connect(self._on_changed)
        commission_layout.addRow("Percentage Fee:", self.commission_percent_spin)

        layout.addWidget(commission_group)

        # Date range group
        date_group = QGroupBox("Simulation Period")
        date_layout = QFormLayout(date_group)

        # Default: 5 years ago to today
        today = date.today()
        five_years_ago = today - timedelta(days=5 * 365)

        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDate(QDate(five_years_ago.year, five_years_ago.month, five_years_ago.day))
        self.start_date_edit.dateChanged.connect(self._on_changed)
        date_layout.addRow("Start Date:", self.start_date_edit)

        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDate(QDate(today.year, today.month, today.day))
        self.end_date_edit.dateChanged.connect(self._on_changed)
        date_layout.addRow("End Date:", self.end_date_edit)

        layout.addWidget(date_group)

        layout.addStretch()

    def _on_changed(self):
        self.parameters_changed.emit()

    def get_parameters(self) -> SimulationParameters:
        """Build SimulationParameters from current form values."""
        start_qdate = self.start_date_edit.date()
        end_qdate = self.end_date_edit.date()

        return SimulationParameters(
            initial_investment=self.initial_spin.value(),
            periodic_investment=self.periodic_spin.value(),
            frequency=self.frequency_combo.currentData(),
            commission_fixed=self.commission_fixed_spin.value(),
            commission_percent=self.commission_percent_spin.value() / 100,  # Convert to decimal
            start_date=date(start_qdate.year(), start_qdate.month(), start_qdate.day()),
            end_date=date(end_qdate.year(), end_qdate.month(), end_qdate.day()),
        )

    def validate(self) -> Tuple[bool, List[str]]:
        """
        Validate current parameters.

        Returns:
            Tuple of (is_valid, list of error messages)
        """
        errors = []

        if self.initial_spin.value() == 0 and self.periodic_spin.value() == 0:
            errors.append("At least one investment amount must be greater than 0")

        start = self.start_date_edit.date()
        end = self.end_date_edit.date()

        if start >= end:
            errors.append("End date must be after start date")

        if end > QDate.currentDate():
            errors.append("End date cannot be in the future")

        return len(errors) == 0, errors

    def set_enabled(self, enabled: bool):
        """Enable or disable all inputs."""
        self.initial_spin.setEnabled(enabled)
        self.periodic_spin.setEnabled(enabled)
        self.frequency_combo.setEnabled(enabled)
        self.commission_fixed_spin.setEnabled(enabled)
        self.commission_percent_spin.setEnabled(enabled)
        self.start_date_edit.setEnabled(enabled)
        self.end_date_edit.setEnabled(enabled)
