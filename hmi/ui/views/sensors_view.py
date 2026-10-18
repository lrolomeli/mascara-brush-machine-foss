"""Vista de Sensores en Vivo.

Solo presentacion: recibe descriptores (tag, etiqueta) y renderiza el
estado ya interpretado por el presentador. No conoce tags del PLC.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.view_models import SensorItem
from hmi.ui.theme import set_property
from hmi.ui.widgets import SimpleLED

COLS = 3


class SensorsView(QWidget):
    """Vista de sensores en vivo con grid de tarjetas."""

    def __init__(self, items: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self._sensor_leds: dict[str, SimpleLED] = {}
        self._sensor_cards: dict[str, QFrame] = {}
        self._build_ui(items)

    def _build_ui(self, items: list[tuple[str, str]]) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        grid = QGridLayout()
        grid.setSpacing(12)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop)

        for idx, (tag, name) in enumerate(items):
            card = self._build_sensor_card(tag, name)
            grid.addWidget(card, idx // COLS, idx % COLS)
            self._sensor_cards[tag] = card

        for col in range(COLS):
            grid.setColumnStretch(col, 1)

        root.addLayout(grid)
        root.addStretch()

    def _build_sensor_card(self, tag: str, name: str) -> QFrame:
        card = QFrame()
        card.setProperty("role", "sensorTile")
        card.setProperty("state", "off")
        card.setMinimumHeight(72)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        led = SimpleLED(12)
        self._sensor_leds[tag] = led
        layout.addWidget(led)

        tag_label = QLabel(tag)
        tag_label.setProperty("role", "accent")
        tag_label.setMinimumWidth(32)
        layout.addWidget(tag_label)

        name_label = QLabel(name)
        name_label.setWordWrap(True)
        layout.addWidget(name_label, stretch=1)

        return card

    def render(self, items: list[SensorItem]) -> None:
        for item in items:
            led = self._sensor_leds.get(item.tag)
            card = self._sensor_cards.get(item.tag)
            if led is None or card is None:
                continue
            led.set_on(item.on)
            set_property(card, "state", "on" if item.on else "off")
