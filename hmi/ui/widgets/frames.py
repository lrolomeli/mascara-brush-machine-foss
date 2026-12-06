"""Contenedores y tarjetas."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout


class SectionFrame(QFrame):
    """Tarjeta con titulo para agrupar controles en vistas."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setProperty("role", "card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)

        self._layout = QVBoxLayout(self)
        self._layout.setSpacing(12)
        self._layout.setContentsMargins(18, 16, 18, 18)

        header = QLabel(title.upper())
        header.setProperty("role", "section")
        self._layout.addWidget(header)

    @property
    def content_layout(self) -> QVBoxLayout:
        return self._layout
