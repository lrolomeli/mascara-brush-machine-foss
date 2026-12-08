"""LEDs e indicadores de estado."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from hmi.ui import theme


class StatusLED(QWidget):
    """Indicador LED circular con label."""

    def __init__(self, label: str = "", color_off: str = theme.BORDER_STRONG,
                 color_on: str = theme.SUCCESS, size: int = 24, parent=None):
        super().__init__(parent)
        self._on = False
        self._color_off = QColor(color_off)
        self._color_on = QColor(color_on)
        self._size = size
        self._label_text = label
        self._font = QFont("Inter", 8)

        # El ancho debe caber la etiqueta; con un ancho fijo se recortaba.
        ancho_etiqueta = QFontMetrics(self._font).horizontalAdvance(label)
        ancho = max(size + 10, ancho_etiqueta + 10) if label else size + 10
        self.setFixedSize(ancho, size + 30 if label else size)

    def set_on(self, on: bool) -> None:
        if on == self._on:
            return
        self._on = on
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self._color_on if self._on else self._color_off
        painter.setPen(QPen(QColor(theme.BORDER), 1))
        painter.setBrush(QBrush(color))
        painter.drawEllipse(5, 2, self._size, self._size)
        painter.end()

        if self._label_text:
            painter2 = QPainter(self)
            painter2.setPen(QPen(QColor(theme.MUTED)))
            painter2.setFont(self._font)
            painter2.drawText(0, self._size + 4, self.width(), 20,
                              Qt.AlignmentFlag.AlignHCenter, self._label_text)
            painter2.end()


class SimpleLED(QWidget):
    """LED circular simple y pequeno para indicadores de estado."""

    def __init__(self, size: int = 14, parent=None):
        super().__init__(parent)
        self._on = False
        self._size = size
        self._color_on = QColor(theme.SUCCESS)
        self._color_off = QColor(theme.BORDER_STRONG)
        self.setFixedSize(size, size)

    def set_on(self, on: bool) -> None:
        if on == self._on:
            return
        self._on = on
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self._color_on if self._on else self._color_off
        painter.setPen(QPen(QColor(theme.BORDER), 1))
        painter.setBrush(QBrush(color))
        painter.drawEllipse(0, 0, self._size, self._size)
        painter.end()
