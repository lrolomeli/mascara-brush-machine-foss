"""Toggles de valvula de la HMI."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hmi.ui.widgets.leds import SimpleLED


class ValveToggle(QWidget):
    """Toggle de valvula neumatica con LED implicito en el estado."""

    toggled_signal = Signal(int, bool)

    def __init__(self, valve_number: int, label: str | None = None, parent=None):
        super().__init__(parent)
        self.setProperty("role", "container")
        self._number = valve_number
        self._active = False
        self._enabled = True
        self._blocked = False

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)
        layout.setContentsMargins(0, 0, 0, 0)

        self._btn = QPushButton("ACTIVAR")
        self._btn.setProperty("variant", "tile")
        self._btn.setMinimumSize(100, 64)
        self._btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn.setCheckable(True)
        self._btn.toggled.connect(self._on_toggled)
        layout.addWidget(self._btn)

        label_row = QHBoxLayout()
        label_row.setSpacing(6)
        label_row.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._led_actual = SimpleLED(10)
        self._lbl = QLabel(label or f"Salida {valve_number}")
        self._lbl.setProperty("role", "muted")
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._lbl.setWordWrap(True)
        label_row.addWidget(self._led_actual)
        label_row.addWidget(self._lbl)
        layout.addLayout(label_row)

        self._block_label = QLabel("")
        self._block_label.setProperty("role", "warning")
        self._block_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._block_label.setWordWrap(True)
        self._block_label.hide()
        layout.addWidget(self._block_label)

    def set_label_text(self, text: str) -> None:
        self._lbl.setText(text)

    def set_button_text(self, text: str) -> None:
        self._btn.setText(text)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        self._refresh_enabled()

    def set_blocked(self, blocked: bool, reason: str = "") -> None:
        self._blocked = bool(blocked)
        self._block_label.setText(reason)
        self._block_label.setVisible(bool(blocked and reason))
        self._refresh_enabled()

    def _refresh_enabled(self) -> None:
        self._btn.setEnabled(self._enabled and not self._blocked)

    def _on_toggled(self, checked: bool) -> None:
        self._active = checked
        self._btn.setText("APAGAR" if checked else "ACTIVAR")
        self.toggled_signal.emit(self._number, checked)

    def set_state(self, active: bool) -> None:
        if active == self._active:
            return
        self._active = active
        self._btn.blockSignals(True)
        self._btn.setChecked(active)
        self._btn.blockSignals(False)
        self._btn.setText("APAGAR" if active else "ACTIVAR")

    def set_actual(self, on: bool) -> None:
        """Estado real de la salida fisica (realimentacion Y*)."""
        self._led_actual.set_on(on)
