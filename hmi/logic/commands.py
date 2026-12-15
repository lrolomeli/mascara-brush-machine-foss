"""Enrutado de intenciones de la UI hacia tags del PLC.

`CommandRouter` es la unica capa que conoce la correspondencia
intencion -> tag. Las vistas emiten intenciones semanticas; el router
las traduce a escrituras y las delega en un callable (`write`).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from hmi.logic import tags
from hmi.logic.encoding import split_dint


class CommandRouter:
    """Traduce acciones de UI a escrituras de tags."""

    def __init__(self, write: Callable[[str, Any], None],
                 output_tags: Iterable[str] = ()):
        self._write = write
        self._output_tags = list(output_tags)

    # --- Maquina ---
    def start(self) -> None:
        self._write(tags.CMD_START, True)

    def cycle_stop(self) -> None:
        self._write(tags.CMD_CYCLE_STOP, True)

    def reset(self) -> None:
        self._write(tags.CMD_PAUSE, True)

    def step(self) -> None:
        self._write(tags.BTN_STEP, True)

    def step_jump(self, sub: int, step: int) -> None:
        """Salta a un paso concreto de una subrutina (solo debug)."""
        self._write(tags.SUB_SELECT, sub)
        self._write(tags.STEP_TARGET, step)
        self._pulse(tags.CMD_STEP_JUMP)

    def ack_alarms(self) -> None:
        self._write(tags.ACK_ALARMS, True)

    def set_mode(self, manual: bool) -> None:
        self._write(tags.MODE_AUTO, not manual)
        self._write(tags.MODE_MANUAL, manual)

    def set_continuous(self, active: bool) -> None:
        self._write(tags.S4_CONTINUOUS, active)

    def set_step(self, active: bool) -> None:
        self._write(tags.MODE_STEP, active)

    def set_debug(self, active: bool) -> None:
        self._write(tags.MODE_DEBUG, active)

    def set_servo_disabled(self, disabled: bool) -> None:
        """Marca el servo como no instalado (pruebas sin servo)."""
        self._write(tags.SERVO_DISABLED, 1 if disabled else 0)

    # --- Salidas forzadas (modo manual) ---
    def set_output(self, tag: str, state: bool) -> None:
        self._write(tag, state)

    def clear_outputs(self) -> None:
        """Apaga todos los CMD_* de las salidas de maquina."""
        for tag in self._output_tags:
            self._write(tag, False)

    # --- Servo (control general) ---
    def servo_jog(self, direction: str, active: bool) -> None:
        tag = tags.SERVO_JOG_FWD if direction == "fwd" else tags.SERVO_JOG_REV
        self._write(tag, active)

    def servo_speed(self, value: int) -> None:
        self._write(tags.SERVO_SPEED, value)

    def servo_target(self, value: int) -> None:
        self._write(tags.SERVO_POS_TARGET, value)

    # --- Servo test (pulsos/dir/enable) ---
    def servo_enable(self, active: bool) -> None:
        self._write(tags.CMD_ENABLE, active)

    def servo_home(self) -> None:
        self._pulse(tags.CMD_HOME)

    def servo_move(self) -> None:
        self._pulse(tags.CMD_MOVE)

    def servo_move_to(self, position: int) -> None:
        """Escribe la POS actual y lanza MOVE absoluto."""
        lo, hi = split_dint(position)
        self._write(tags.SERVO_POS_LO, lo)
        self._write(tags.SERVO_POS_HI, hi)
        self._write(tags.CMD_MOVE, True)

    def servo_reset_state(self) -> None:
        """Recupera el servo: reset general + reset de fallo."""
        self._write(tags.CMD_PAUSE, True)
        self._write(tags.CMD_RESET_FAULT, True)

    def servo_stop(self) -> None:
        self._pulse(tags.CMD_STOP)

    def servo_reset_fault(self) -> None:
        self._pulse(tags.CMD_RESET_FAULT)

    def servo_jog_test(self, direction: str, active: bool) -> None:
        tag = tags.CMD_JOG_FWD if direction == "fwd" else tags.CMD_JOG_REV
        self._write(tag, active)

    def apply_servo_params(self, minf: int, time_ms: int, maxf: int,
                           pos: int, dirc: int, mode: int) -> None:
        self._write(tags.SERVO_MINF, minf)
        self._write(tags.SERVO_TIME, time_ms)
        lo, hi = split_dint(maxf)
        self._write(tags.SERVO_MAXF_LO, lo)
        self._write(tags.SERVO_MAXF_HI, hi)
        lo, hi = split_dint(pos)
        self._write(tags.SERVO_POS_LO, lo)
        self._write(tags.SERVO_POS_HI, hi)
        self._write(tags.SERVO_DIRC, dirc)
        self._write(tags.SERVO_MODE, mode)

    # --- Velocidad y parametros ---
    def set_servo_maxf(self, value: int) -> None:
        lo, hi = split_dint(value)
        self._write(tags.SERVO_MAXF_LO, lo)
        self._write(tags.SERVO_MAXF_HI, hi)

    def _pulse(self, tag: str) -> None:
        """Escribe un 1; el PLC limpia el registro al aceptar el comando."""
        self._write(tag, True)
