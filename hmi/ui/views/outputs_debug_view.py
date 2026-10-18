"""Vista de Actuadores (Modo Manual).

Permite probar cada salida fisica una a una (forzado manual).
Requiere modo MANUAL para funcionar.
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from hmi.ui.widgets import SectionFrame, ValveToggle

DEBUG_OUTPUTS = [
    ("CMD_Y1", "Y1 Orientadores"),
    ("CMD_Y3", "Y3 Chucks"),
    ("CMD_Y5", "Y5 Sale Pinza"),
    ("CMD_Y6", "Y6 Sube Pinza"),
    ("CMD_Y7", "Y7 Sube Tijera"),
    ("CMD_Y8", "Y8 Cierra Tijera"),
    ("CMD_Y9", "Y9 Pinza"),
    ("CMD_Y10", "Y10 Abre Pinza"),
    ("CMD_Y11", "Y11 Orienta"),
    ("CMD_Y12", "Y12 Cachador"),
    ("CMD_Y14", "Y14 Baja Pinza"),
    ("CMD_Y15", "Y15 P/Dobladora"),
    ("CMD_Y16", "Y16 Lengueta"),
    ("CMD_Y17", "Y17 Cizalla"),
    ("CMD_Y18", "Y18 Empuja Alambre"),
    ("CMD_Y24", "Y24 Cachador"),
    ("CMD_M1", "M1 Retorcido"),
    ("CMD_M2", "M2 Rasurado"),
    ("CMD_M3", "M3 Aspirado"),
]

COLS = 5


class OutputsDebugView(QWidget):
    """Vista de actuadores con forzado manual."""

    output_command = Signal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._toggle_widgets: dict[str, ValveToggle] = {}
        self._hold_until = 0.0
        self._is_manual = True
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        self._warning_label = QLabel("Cambia a modo MANUAL para activar actuadores")
        self._warning_label.setProperty("role", "banner")
        self._warning_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._warning_label)

        out_frame = SectionFrame("Salidas")
        outl = out_frame.content_layout

        grid = QGridLayout()
        grid.setSpacing(12)
        for idx, (tag, label) in enumerate(DEBUG_OUTPUTS):
            vt = ValveToggle(idx + 1)
            vt.set_button_text(tag)
            vt.set_label_text(label)
            vt.toggled_signal.connect(self._on_toggled)
            self._toggle_widgets[tag] = vt
            row = idx // COLS
            col = idx % COLS
            grid.addWidget(vt, row, col)
        outl.addLayout(grid)
        root.addWidget(out_frame)

        root.addStretch()
        self._is_manual = True
        self._warning_label.hide()

    def _on_toggled(self, index: int, state: bool) -> None:
        tag = DEBUG_OUTPUTS[index - 1][0]
        self._hold_until = time.monotonic() + 0.35
        self.output_command.emit(tag, state)

    def _set_toggles_enabled(self, enabled: bool) -> None:
        for vt in self._toggle_widgets.values():
            vt.setEnabled(enabled)

    def set_mode(self, is_manual: bool) -> None:
        if is_manual == self._is_manual:
            return
        self._is_manual = is_manual
        self._warning_label.setVisible(not is_manual)
        self._set_toggles_enabled(is_manual)

    def update_data(self, data: dict) -> None:
        is_manual = data.get("MODE_MANUAL", False)
        self.set_mode(is_manual)

        if time.monotonic() < self._hold_until:
            return

        for tag, _ in DEBUG_OUTPUTS:
            v = data.get(tag)
            if v is not None:
                self._toggle_widgets[tag].set_state(v)
