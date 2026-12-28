"""Panel derecho de controles: solo PARO y RESET."""

from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from hmi.ui import theme
from hmi.ui.icons import icon
from hmi.ui.widgets import IndustrialButton


class ControlsPanel(QWidget):
    """Controles globales de paro y reset."""

    stop_requested = Signal()
    reset_requested = Signal()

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

        layout.addSpacing(4)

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

        layout.addStretch()

    def set_connected(self, connected: bool) -> None:
        self._btn_stop.setEnabled(bool(connected))
        self._btn_reset.setEnabled(bool(connected))
