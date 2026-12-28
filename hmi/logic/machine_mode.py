"""Controlador del modo de maquina (MANUAL/AUTOMATIC) y su debounce."""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from hmi.logic import tags
from hmi.logic.commands import CommandRouter
from hmi.logic.view_models import MachineMode

HOLD_SECONDS = 0.35


class MachineModeController(QObject):
    """Sincroniza el modo MANUAL/AUTOMATIC entre UI y PLC."""

    mode_changed = Signal(str)
    state_changed = Signal(object)

    def __init__(self, commands: CommandRouter,
                 now: Callable[[], float] = time.monotonic, parent=None):
        super().__init__(parent)
        self._commands = commands
        self._now = now
        # Arranca en AUTOMATICO: el modo manual exige PIN de operario.
        self._manual = False
        self._hold_until = 0.0
        self._connected = False

    @property
    def current_mode(self) -> str:
        return "MANUAL" if self._manual else "AUTOMATIC"

    @property
    def in_hold(self) -> bool:
        """True mientras se ignora el eco del PLC tras pedir un modo."""
        return self._now() < self._hold_until

    def set_connected(self, connected: bool) -> None:
        self._connected = connected
        if connected:
            # Sincroniza el modo inicial con el PLC al conectar.
            self._commands.set_continuous(False)
            self._commands.set_step(False)
            self._commands.set_mode(self._manual)

    def request_mode(self, mode: str) -> None:
        """El usuario cambio de modo: escribe al PLC y evita rebote."""
        self._hold_until = self._now() + HOLD_SECONDS
        self._manual = mode != "AUTOMATIC"
        if self._manual:
            # No arrastrar forzados ni modo paso a paso de una sesion anterior.
            self._commands.clear_outputs()
            self._commands.set_step(False)
        else:
            # Al salir de manual tampoco deben quedar forzados activos.
            self._commands.clear_outputs()
        self._commands.set_mode(self._manual)
        self.mode_changed.emit("MANUAL" if self._manual else "AUTOMATIC")
        self._emit_state(in_reset=True, continuous=False)

    def update_data(self, data: dict) -> None:
        if not self._connected or self._now() < self._hold_until:
            self._emit_state(in_reset=True, continuous=False)
            return

        # El estado del PLC manda: MACHINE_STATE=4 es MANUAL efectivo y
        # MACHINE_STATE=2 es AUTOMATICO. En alarma/E-stop cae a MODE_MANUAL
        # para no perder el modo solicitado.
        state = data.get(tags.MACHINE_STATE)
        if state in (2, 4):
            manual = int(state) == 4
        elif tags.MODE_MANUAL in data:
            manual = bool(data[tags.MODE_MANUAL])
        else:
            manual = self._manual
        if manual != self._manual:
            self._manual = manual
            self.mode_changed.emit("MANUAL" if manual else "AUTOMATIC")

        in_reset = all(
            int(data.get(tag, 0)) == 0
            for tag in (tags.PASO_ALAMBRE, tags.PASO_PINZA, tags.PASO_SUB3)
        )
        continuous = bool(data.get(tags.S4_CONTINUOUS, False))
        step_mode = bool(data.get(tags.MODE_STEP, False))
        debug = bool(data.get(tags.MODE_DEBUG, False))
        self._emit_state(in_reset, continuous, step_mode, debug)

    def _emit_state(self, in_reset: bool, continuous: bool,
                    step_mode: bool = False, debug: bool = False) -> None:
        self.state_changed.emit(MachineMode(
            is_manual=self._manual,
            in_reset=in_reset,
            continuous=continuous,
            debug_enabled=not continuous,
            step_mode=step_mode,
            debug=debug,
        ))
