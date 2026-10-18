"""Maquina de estados del barrido de frecuencia del servo.

Extraida de la vista para poder probarse sin UI. El timer solo dispara
`step()`; en tests se puede llamar `step()` directamente.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

from hmi.logic.commands import CommandRouter
from hmi.logic.view_models import SweepRow


class ServoSweepController(QObject):
    """Ejecuta el barrido JOG+/JOG- para buscar el limite fiable."""

    status_changed = Signal(str)
    row_recorded = Signal(object)
    running_changed = Signal(bool)

    def __init__(self, commands: CommandRouter, parent=None):
        super().__init__(parent)
        self._commands = commands
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.step)

        self._freqs: list[int] = []
        self._idx = 0
        self._state = ""
        self._pos0 = 0
        self._pos1 = 0
        self._latest_pos = 0
        self._running = False
        self._jog_ms = 1200
        self._settle_ms = 300

    def is_running(self) -> bool:
        return self._running

    def start(self, freqs: list[int], jog_ms: int, settle_ms: int) -> None:
        self._freqs = list(freqs)
        self._idx = 0
        self._jog_ms = jog_ms
        self._settle_ms = settle_ms
        self._running = True
        self.running_changed.emit(True)
        self.status_changed.emit("Configurando...")
        self._advance("CONFIG", 0)

    def cancel(self) -> None:
        self._timer.stop()
        self._running = False
        self._safe_stop()
        self.running_changed.emit(False)
        self.status_changed.emit("Cancelado.")

    def update_position(self, position: int) -> None:
        self._latest_pos = position

    # ------------------------------------------------------------------
    # Maquina de estados
    # ------------------------------------------------------------------
    def step(self) -> None:
        if not self._running:
            return
        state = self._state

        if state == "CONFIG":
            self._commands.servo_enable(True)
            self._commands.set_servo_mode(1)
            self._commands.set_servo_dirc(0)
            self._advance("SET_FREQ", 400)
        elif state == "SET_FREQ":
            freq = self._freqs[self._idx]
            self._commands.set_servo_maxf(freq)
            self.status_changed.emit(
                f"MAXF={freq} Hz  (paso {self._idx + 1}/{len(self._freqs)})")
            self._advance("READ0", 300)
        elif state == "READ0":
            self._pos0 = self._latest_pos
            self._commands.servo_jog_test("fwd", True)
            self._advance("FWD_OFF", self._jog_ms)
        elif state == "FWD_OFF":
            self._commands.servo_jog_test("fwd", False)
            self._advance("READ1", self._settle_ms)
        elif state == "READ1":
            self._pos1 = self._latest_pos
            self._commands.servo_jog_test("rev", True)
            self._advance("REV_OFF", self._jog_ms)
        elif state == "REV_OFF":
            self._commands.servo_jog_test("rev", False)
            self._advance("READ2", self._settle_ms)
        elif state == "READ2":
            self._record_row(self._latest_pos)
            self._idx += 1
            if self._idx < len(self._freqs):
                self._advance("SET_FREQ", 0)
            else:
                self._advance("DONE", 0)
        elif state == "DONE":
            self._finish("Barrido finalizado.")

    def _advance(self, state: str, delay_ms: int) -> None:
        self._state = state
        self._timer.start(delay_ms)

    def _record_row(self, pos2: int) -> None:
        freq = self._freqs[self._idx]
        jog_s = self._jog_ms / 1000.0
        d_fwd = self._pos1 - self._pos0
        d_rev = pos2 - self._pos1
        retorno = abs(pos2 - self._pos0)
        esperado = freq * jog_s
        ratio = abs(d_fwd) / esperado if esperado else 0.0
        revisar = ratio < 0.85

        self.row_recorded.emit(SweepRow(
            maxf=freq,
            pos_ini=self._pos0,
            d_fwd=d_fwd,
            d_rev=d_rev,
            retorno=retorno,
            ratio=ratio,
            estado="REVISAR" if revisar else "OK",
            revisar=revisar,
        ))

    def _finish(self, message: str) -> None:
        self._running = False
        self._safe_stop()
        self.running_changed.emit(False)
        self.status_changed.emit(message)

    def _safe_stop(self) -> None:
        self._commands.servo_jog_test("fwd", False)
        self._commands.servo_jog_test("rev", False)
        self._commands.servo_stop()
