"""Vista de Actuadores (Modo Manual).

Solo presentacion: recibe descriptores y estado del presentador. Emite la
intencion `output_command(tag, state)` al router de comandos.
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

from hmi.logic.view_models import OutputItem
from hmi.ui.widgets import SectionFrame, ValveToggle

COLS = 5


class OutputsDebugView(QWidget):
    """Vista de actuadores con forzado manual."""

    output_command = Signal(str, bool)

    def __init__(self, items: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self._toggle_widgets: dict[str, ValveToggle] = {}
        self._hold_until = 0.0
        self._is_manual = True
        self._build_ui(items)

    def _build_ui(self, items: list[tuple[str, str]]) -> None:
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
        for idx, (tag, label) in enumerate(items):
            vt = ValveToggle(idx + 1)
            vt.set_button_text(tag)
            vt.set_label_text(label)
            vt.toggled_signal.connect(self._on_toggled)
            self._toggle_widgets[tag] = vt
            grid.addWidget(vt, idx // COLS, idx % COLS)
        outl.addLayout(grid)
        root.addWidget(out_frame)

        root.addStretch()
        self._warning_label.hide()

    def _on_toggled(self, index: int, state: bool) -> None:
        tag = list(self._toggle_widgets.keys())[index - 1]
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

    def render(self, items: list[OutputItem]) -> None:
        if time.monotonic() < self._hold_until:
            return
        for item in items:
            widget = self._toggle_widgets.get(item.tag)
            if widget is not None:
                widget.set_state(item.on)
