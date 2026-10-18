"""Vista de Sensores en Vivo.

Muestra todos los sensores de la maquina con su estado en tiempo real.
Grid de 3 columnas con LED + nombre completo del sensor.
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

from hmi.ui.theme import set_property
from hmi.ui.widgets import SimpleLED

SENSORS = [
    ("S8", "FALTA CERDA"),
    ("S9", "ORIENTADOR LISTO"),
    ("S10", "CAMINO LIBRE RASURADORA"),
    ("S11", "RASURADORA BAJANDO"),
    ("S12", "TIJERA ARRIBA LISTO"),
    ("S13", "CEPILLO CORTADO FIN DE CICLO"),
    ("S14", "PINZA ABAJO"),
    ("S15", "CENTRADO DE PINZA"),
    ("S16", "PINZA ARRIBA"),
    ("S17", "PINZA ADELANTE"),
    ("S18", "ENTRA CIZALLA"),
    ("S19", "REGRESA CUCHILLA DOBLADORA"),
    ("S20", "ALAMBRE EN POS. FINAL LENGÜETA"),
    ("S21", "PEINE CARGADO DE NYLON"),
    ("S22", "ALAMBRE EN POS. INICIAL LENGÜETA"),
    ("S23", "PRESION NEUMATICA DE MAQUINA"),
]

COLS = 3


class SensorsView(QWidget):
    """Vista de sensores en vivo con grid de tarjetas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._sensor_leds: dict[str, SimpleLED] = {}
        self._sensor_cards: dict[str, QFrame] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        grid = QGridLayout()
        grid.setSpacing(12)
        grid.setAlignment(Qt.AlignmentFlag.AlignTop)

        for idx, (tag, name) in enumerate(SENSORS):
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

    def update_data(self, data: dict) -> None:
        for tag, led in self._sensor_leds.items():
            on = bool(data.get(tag, False))
            led.set_on(on)
            set_property(self._sensor_cards[tag], "state", "on" if on else "off")
