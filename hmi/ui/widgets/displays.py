"""Displays numericos."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout


class ServoPositionDisplay(QFrame):
    """Display numerico grande tipo HMI industrial para posicion servo."""

    def __init__(self, label: str = "Posicion", parent=None):
        super().__init__(parent)
        self.setProperty("role", "card")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)
        layout.setContentsMargins(18, 14, 18, 14)

        title = QLabel(label.upper())
        title.setProperty("role", "section")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(title)

        self._value_label = QLabel("0")
        self._value_label.setProperty("role", "value")
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self._value_label)

    def set_value(self, value: int | float) -> None:
        text = f"{value:,}" if isinstance(value, int) else str(value)
        if self._value_label.text() != text:
            self._value_label.setText(text)
