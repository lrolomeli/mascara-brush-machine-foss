"""Panel derecho de controles de maquina."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.view_models import MachineMode
from hmi.ui import theme
from hmi.ui.icons import icon
from hmi.ui.widgets import IndustrialButton, ModeToggle


class ControlsPanel(QWidget):
    """Controles de modo, marcha, paro y opciones de ciclo."""

    start_requested = Signal()
    stop_requested = Signal()
    reset_requested = Signal()
    mode_changed = Signal(str)
    continuous_changed = Signal(bool)
    step_changed = Signal(bool)
    debug_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("controlsPanel")
        self.setFixedWidth(200)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 20, 16, 20)

        title = QLabel("CONTROLES")
        title.setProperty("role", "section")
        layout.addWidget(title)

        self._mode_toggle = ModeToggle()
        self._mode_toggle.mode_changed.connect(self.mode_changed.emit)
        layout.addWidget(self._mode_toggle)

        layout.addSpacing(4)

        self._btn_start = IndustrialButton("INICIO", "start", 0, 96)
        self._btn_start.setIcon(icon("play", theme.WHITE))
        self._btn_start.setIconSize(QSize(22, 22))
        self._btn_start.clicked.connect(self.start_requested.emit)
        self._btn_start.hide()
        layout.addWidget(self._btn_start)

        self._btn_stop = IndustrialButton("PARO", "stop", 0, 96)
        self._btn_stop.setIcon(icon("stop", theme.WHITE))
        self._btn_stop.setIconSize(QSize(22, 22))
        self._btn_stop.clicked.connect(self.stop_requested.emit)
        layout.addWidget(self._btn_stop)

        self._btn_reset = IndustrialButton("RESET", "reset", 0, 64)
        self._btn_reset.setIcon(icon("reset", theme.TEXT))
        self._btn_reset.setIconSize(QSize(22, 22))
        self._btn_reset.clicked.connect(self.reset_requested.emit)
        layout.addWidget(self._btn_reset)

        layout.addSpacing(16)

        self._toggle_continuous = QCheckBox("CONTINUO")
        self._toggle_continuous.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_continuous.stateChanged.connect(
            lambda state: self.continuous_changed.emit(
                state == Qt.CheckState.Checked.value))
        layout.addWidget(self._toggle_continuous)
        self._toggle_continuous.hide()

        self._toggle_step = QCheckBox("PASO A PASO")
        self._toggle_step.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_step.stateChanged.connect(
            lambda state: self.step_changed.emit(
                state == Qt.CheckState.Checked.value))
        layout.addWidget(self._toggle_step)
        self._toggle_step.hide()

        self._check_debug = QCheckBox("DEBUG")
        self._check_debug.setCursor(Qt.CursorShape.PointingHandCursor)
        self._check_debug.stateChanged.connect(
            lambda state: self.debug_changed.emit(
                state == Qt.CheckState.Checked.value))
        layout.addWidget(self._check_debug)

        layout.addStretch()

    def apply_mode(self, mode: MachineMode) -> None:
        """Ajusta visibilidad/habilitacion segun el estado de la maquina."""
        self._mode_toggle.setEnabled(mode.in_reset)
        self._btn_start.setVisible(not mode.is_manual)
        self._toggle_continuous.setVisible(not mode.is_manual)
        self._toggle_step.setVisible(not mode.is_manual)
        self._check_debug.setVisible(mode.is_manual)
        self._check_debug.setEnabled(mode.debug_enabled)
        if mode.continuous and self._check_debug.isChecked():
            self._check_debug.setChecked(False)

    def set_mode(self, mode: str) -> None:
        self._mode_toggle.set_mode(mode)
