"""Botones industriales."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton


class IndustrialButton(QPushButton):
    """Boton tactil industrial grande con variantes semanticas.

    Por defecto no es checkable: los botones de comando deben ser pulsaciones
    momentaneas. Para un boton con estado (p. ej. ENABLE) usar
    ``checkable=True``.
    """

    VARIANTS = {
        "primary": "primary",
        "start": "primary",
        "neutral": "secondary",
        "reset": "secondary",
        "stop": "danger",
        "red_stop": "danger",
        "emergency": "danger",
        "pause": "warning",
        "cycle_stop": "warning",
    }

    def __init__(self, label: str, style: str = "neutral",
                 min_width: int = 160, min_height: int = 72,
                 checkable: bool = False, parent=None):
        super().__init__(label, parent)
        self.setProperty("variant", self.VARIANTS.get(style, "secondary"))
        self.setMinimumSize(min_width, min_height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(checkable)
