"""QThread worker for running simulations."""

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from ...core.portfolio import Portfolio
from ...core.simulation import SimulationEngine, SimulationParameters, SimulationResult


class SimulationWorker(QObject):
    """Worker for running investment simulations in background."""

    finished = pyqtSignal(object)  # Emits SimulationResult
    error = pyqtSignal(str)
    progress = pyqtSignal(str)  # Status message

    def __init__(self, portfolio: Portfolio, params: SimulationParameters):
        super().__init__()
        self.portfolio = portfolio
        self.params = params
        self._is_cancelled = False

    @pyqtSlot()
    def run(self):
        """Execute the simulation."""
        try:
            self.progress.emit("Running simulation...")

            engine = SimulationEngine(self.portfolio)
            result = engine.simulate_dca(self.params)

            if not self._is_cancelled:
                self.finished.emit(result)

        except Exception as e:
            self.error.emit(f"Simulation failed: {str(e)}")

    def cancel(self):
        """Cancel the operation."""
        self._is_cancelled = True
