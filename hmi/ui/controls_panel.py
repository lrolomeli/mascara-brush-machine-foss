"""Panel derecho de controles de maquina."""

from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from hmi.logic.view_models import MachineMode
from hmi.ui import theme
from hmi.ui.icons import icon
from hmi.ui.theme import set_property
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
        self._hint_label.setProperty("role", "itemTitle")
        self._hint_label.setWordWrap(True)
        layout.addWidget(self._hint_label)

        layout.addStretch()

    def _mark_attention(self, action: str | None) -> None:
        for name, button in (("start", self._btn_start),
                             ("stop", self._btn_stop),
                             ("reset", self._btn_reset)):
            set_property(button, "attention", name == action)

    def apply_mode(self, mode: MachineMode, *,
                   connected: bool = True,
                   manual_authorized: bool = True) -> None:
        """Ajusta visibilidad/habilitacion y sugiere el siguiente paso."""
        self._mode_toggle.setEnabled(mode.in_reset)
        self._btn_start.setVisible(not mode.is_manual)

        attention: str | None = None
        if not connected:
            texto = "Sin conexión con el PLC. Revisa el cable o Configuración."
        elif not mode.in_reset:
            if mode.step_mode and not mode.is_manual:
                texto = "Paso a paso activo. Pulsa RESET para terminar."
                attention = "reset"
            else:
                texto = "La máquina está en marcha o a medias. Pulsa RESET para detener y cambiar de modo."
                attention = "stop"
        elif mode.is_manual:
            if manual_authorized:
                texto = "Modo válvulas. Abre la pestaña Válvulas y elige una."
            else:
                texto = "Modo MANUAL bloqueado: introduce el PIN de operario."
        elif mode.step_mode:
            texto = "Paso a paso activo. Ve a Marcha y pulsa SIGUIENTE PASO."
        else:
            texto = "Todo listo. Pulsa INICIO para arrancar la máquina."
            attention = "start"
        self._hint_label.setText(texto)
        self._mark_attention(attention)

    def set_mode(self, mode: str) -> None:
        self._mode_toggle.set_mode(mode)
