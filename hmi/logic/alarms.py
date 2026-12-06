"""Controlador de alarmas con timestamps estables."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import QObject, Signal


def _default_clock() -> str:
    return datetime.now().strftime("%H:%M:%S")


class AlarmController(QObject):
    """Detecta alarmas activas y notifica solo cuando cambia el conjunto."""

    alarms_changed = Signal(list)

    def __init__(self, definitions: list[tuple[str, str]] | None = None,
                 clock: Callable[[], str] = _default_clock, parent=None):
        super().__init__(parent)
        self._definitions = list(definitions or [])
        self._clock = clock
        self._since: dict[str, str] = {}
        self._signature: tuple[str, ...] | None = None

    def update_data(self, data: dict) -> None:
        active = [name for tag, name in self._definitions if data.get(tag, False)]

        now = self._clock()
        for name in list(self._since):
            if name not in active:
                del self._since[name]
        for name in active:
            self._since.setdefault(name, now)

        signature = tuple(active)
        if signature == self._signature:
            return
        self._signature = signature
        alarms = [{"name": name, "timestamp": self._since[name]}
                  for name in active]
        self.alarms_changed.emit(alarms)

    def dismiss(self) -> None:
        """Oculta el estado actual; el proximo poll reemite si sigue activo."""
        self._signature = None
