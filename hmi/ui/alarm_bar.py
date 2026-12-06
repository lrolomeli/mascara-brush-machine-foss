"""Barra de alarmas de la parte superior central."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget


class AlarmBar(QFrame):
    """Barra de alarmas en la parte superior central."""

    alarms_cleared = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._signature: tuple[str, ...] | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        self.setProperty("role", "alarm")
        self.setFixedHeight(52)

        layout = QHBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(16, 0, 10, 0)

        self._title = QLabel("ALARMAS")
        self._title.setProperty("role", "danger")
        layout.addWidget(self._title)

        self._alarm_container = QWidget()
        self._alarm_container.setProperty("role", "container")
        self._alarm_container_layout = QHBoxLayout(self._alarm_container)
        self._alarm_container_layout.setContentsMargins(0, 0, 0, 0)
        self._alarm_container_layout.setSpacing(18)
        layout.addWidget(self._alarm_container, stretch=1)

        self._btn_clear = QPushButton("Limpiar")
        self._btn_clear.setProperty("variant", "ghost")
        self._btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_clear.clicked.connect(self._on_clear_alarms)
        layout.addWidget(self._btn_clear)

        self.setVisible(False)

    def _on_clear_alarms(self) -> None:
        # Resetear la firma local para que el siguiente update_alarms vuelva a
        # mostrar la alarma si la condicion fisica sigue activa.
        self._signature = None
        self.alarms_cleared.emit()
        self.setVisible(False)

    def update_alarms(self, alarms: list[dict]) -> None:
        signature = tuple(alarm["name"] for alarm in alarms)
        if signature == self._signature:
            return
        self._signature = signature

        while self._alarm_container_layout.count():
            item = self._alarm_container_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for alarm in alarms:
            label = QLabel(f"⚠ {alarm['name']}  ·  {alarm['timestamp']}")
            label.setProperty("role", "danger")
            self._alarm_container_layout.addWidget(label)

        self._alarm_container_layout.addStretch()
        self.setVisible(bool(alarms))
