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
from hmi.ui.widgets import IndustrialButton, SectionFrame, ValveToggle

COLS = 5


class OutputsDebugView(QWidget):
    """Vista de actuadores con forzado manual."""

    output_command = Signal(str, bool)
    clear_outputs_requested = Signal()

    PENDING_TIMEOUT_SECONDS = 1.5

    def __init__(self, items: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self._toggle_widgets: dict[str, ValveToggle] = {}
        self._pending: dict[str, tuple[bool, float]] = {}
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
            vt.toggled_signal.connect(
                lambda _index, state, tag=tag: self._on_toggled(tag, state))
            self._toggle_widgets[tag] = vt
            grid.addWidget(vt, idx // COLS, idx % COLS)
        outl.addLayout(grid)

        self._btn_clear = IndustrialButton("APAGAR SALIDAS", "stop", 260, 64)
        self._btn_clear.clicked.connect(self._on_clear)
        outl.addWidget(self._btn_clear, alignment=Qt.AlignmentFlag.AlignHCenter)

        root.addWidget(out_frame)

        root.addStretch()
        self._warning_label.hide()

    def _on_toggled(self, tag: str, state: bool) -> None:
        # Mantener el estado pedido hasta que el PLC lo confirme; evita el
        # rebote visual cuando el eco llega en el siguiente ciclo de lectura.
        self._pending[tag] = (
            state, time.monotonic() + self.PENDING_TIMEOUT_SECONDS)
        self.output_command.emit(tag, state)

    def _on_clear(self) -> None:
        deadline = time.monotonic() + self.PENDING_TIMEOUT_SECONDS
        self._pending = {
            tag: (False, deadline) for tag in self._toggle_widgets}
        for widget in self._toggle_widgets.values():
            widget.set_state(False)
        self.clear_outputs_requested.emit()

    def _set_toggles_enabled(self, enabled: bool) -> None:
        for vt in self._toggle_widgets.values():
            vt.setEnabled(enabled)

    def set_mode(self, is_manual: bool) -> None:
        if is_manual == self._is_manual:
            return
        self._is_manual = is_manual
        self._pending.clear()
        self._warning_label.setVisible(not is_manual)
        self._set_toggles_enabled(is_manual)
        self._btn_clear.setEnabled(is_manual)

    def render(self, items: list[OutputItem]) -> None:
        now = time.monotonic()
        for item in items:
            widget = self._toggle_widgets.get(item.tag)
            if widget is None:
                continue
            pending = self._pending.get(item.tag)
            if pending is not None:
                expected, deadline = pending
                if item.on == expected or now >= deadline:
                    del self._pending[item.tag]
                    widget.set_state(item.on)
                else:
                    widget.set_state(expected)
            else:
                widget.set_state(item.on)
            widget.set_actual(item.actual)
