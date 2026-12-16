"""Panel derecho de controles de maquina."""

from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from hmi.logic.view_models import MachineMode
from hmi.ui import theme
from hmi.ui.icons import icon
from hmi.ui.widgets import IndustrialButton, ModeToggle


class ControlsPanel(QWidget):
    """Controles globales de modo, marcha, paro y reset."""

    start_requested = Signal()
    stop_requested = Signal()
    reset_requested = Signal()
    mode_changed = Signal(str)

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

        layout.addSpacing(8)

        self._hint_label = QLabel("")
        self._hint_label.setProperty("role", "muted")
        self._hint_label.setWordWrap(True)
        layout.addWidget(self._hint_label)

        layout.addStretch()

    def apply_mode(self, mode: MachineMode) -> None:
        """Ajusta visibilidad/habilitacion segun el estado de la maquina."""
        self._mode_toggle.setEnabled(mode.in_reset)
        self._btn_start.setVisible(not mode.is_manual)
        if not mode.in_reset:
            if mode.step_mode and not mode.is_manual:
                texto = "Depuracion activa. Pulsa RESET para salir."
            else:
                texto = "Pulsa RESET para cambiar de modo."
        elif mode.is_manual:
            texto = ("MANUAL: forzado de salidas. "
                     "Cambia a AUTOMATICO para marchar.")
        elif mode.step_mode:
            texto = "Depuracion paso a paso activa. Usa la pestana Marcha."
        else:
            texto = "AUTOMATICO: pulsa INICIO para marchar."
        self._hint_label.setText(texto)

    def set_mode(self, mode: str) -> None:
        self._mode_toggle.set_mode(mode)
