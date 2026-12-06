"""Colector: traduce los eventos del nucleo en filas persistentes.

Se suscribe al ``EventBus`` del runtime y no conoce Qt ni la API. Corre en el
hilo del actor Modbus, asi que solo hace operaciones no bloqueantes sobre el
almacen (encolar).

Que guarda:

- **Telemetria**: digitales solo cuando cambian; analogicos del servo a la
  frecuencia configurada.
- **Eventos**: alarmas (alta/baja), comandos (incluidos los rechazados),
  cambios de modo, mando (lease) y conexion.
- **Ciclos**: de RESET a RESET, con pasos maximos, alarmas y movimientos.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime, timezone

from hmi.core.events import (
    EVENT_COMMAND,
    EVENT_CONNECTION,
    EVENT_CONTROL,
    EVENT_DATA,
    EVENT_ERROR,
)
from hmi.core.state import MachineSnapshot, MachineState
from hmi.db.timeutil import utc_now
from hmi.logic.machine import MachineModel

logger = logging.getLogger(__name__)

# Analogo: se muestrea a rate_hz aunque no cambie.
ANALOG_TAGS = ("servo.position", "servo.target", "servo.speed", "servo.torque")

# No repetir el mismo error mas de una vez por minuto.
ERROR_THROTTLE_S = 60.0


class TelemetryCollector:
    """Suscriptor del runtime que alimenta un ``TelemetryStore``."""

    def __init__(self, store, model: MachineModel, *, machine_id: str = "ma1",
                 rate_hz: float = 1.0,
                 clock: Callable[[], float] = time.monotonic,
                 wall_clock: Callable[[], str] = utc_now):
        self._store = store
        self._model = model
        self._machine_id = machine_id
        self._period = 1.0 / max(0.1, float(rate_hz))
        self._clock = clock
        self._wall_clock = wall_clock
        self._state = MachineState(
            model, wall_clock=lambda: datetime.now(timezone.utc))
        self._runtime = None
        self._prev: MachineSnapshot | None = None
        self._last_digital: dict[str, float] = {}
        self._last_analog_at = float("-inf")
        self._labels = {alarma.tag: alarma.label for alarma in model.alarms}
        self._in_cycle = False
        self._cycle: dict = {}
        self._last_error = ("", 0.0)

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    def attach(self, runtime) -> None:
        self._runtime = runtime
        runtime.subscribe(self._on_event)

    def detach(self) -> None:
        if self._runtime is not None:
            self._runtime.unsubscribe(self._on_event)
            self._runtime = None

    def close_open_cycle(self) -> None:
        """Registra como interrumpido un ciclo abierto al parar."""
        if self._in_cycle:
            self._close_cycle(None, completed=False, detail="interrumpido")

    # ------------------------------------------------------------------
    # Eventos
    # ------------------------------------------------------------------
    def _on_event(self, event: str, payload: object) -> None:
        if event == EVENT_DATA:
            self._on_data(payload)
        elif event == EVENT_CONNECTION:
            self._on_connection(bool(payload))
        elif event == EVENT_COMMAND:
            self._on_command(payload)
        elif event == EVENT_CONTROL:
            self._on_control(payload)
        elif event == EVENT_ERROR:
            self._on_error(str(payload))

    def _on_data(self, data: dict) -> None:
        previo = self._prev
        actual = self._state.update(data)
        self._record_telemetry(actual)
        self._detect_mode(previo, actual)
        self._detect_alarms(previo, actual)
        self._detect_cycle(actual)
        self._prev = actual

    def _on_connection(self, conectado: bool) -> None:
        self._store.enqueue_event(
            "connection",
            severity="info" if conectado else "warning",
            target="up" if conectado else "down",
            detail="PLC conectado" if conectado else "PLC sin conexion",
        )

    def _on_command(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        correcto = bool(payload.get("ok"))
        motivo = payload.get("reason") or payload.get("code") or "ok"
        self._store.enqueue_event(
            "command",
            severity="info" if correcto else "warning",
            actor=payload.get("client_id"),
            target=payload.get("action"),
            value=payload.get("params"),
            detail=str(motivo),
        )

    def _on_control(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return
        self._store.enqueue_event(
            "lease",
            severity="info",
            actor=payload.get("holder"),
            target=payload.get("event"),
            value={"local": bool(payload.get("local"))},
        )

    def _on_error(self, mensaje: str) -> None:
        ahora = self._clock()
        anterior, cuando = self._last_error
        if mensaje == anterior and ahora - cuando < ERROR_THROTTLE_S:
            return
        self._last_error = (mensaje, ahora)
        self._store.enqueue_event("error", severity="warning", detail=mensaje)

    # ------------------------------------------------------------------
    # Telemetria
    # ------------------------------------------------------------------
    def _record_telemetry(self, snap: MachineSnapshot) -> None:
        valores: dict[str, float] = {
            "mode.manual": float(snap.is_manual),
            "mode.continuous": float(snap.continuous),
            "mode.step": float(snap.step_mode),
            "mode.debug": float(snap.debug),
            "mode.in_reset": float(snap.in_reset),
            "step.wire": float(snap.step_wire),
            "step.grip": float(snap.step_grip),
        }
        for sensor in snap.sensors:
            valores[f"sensor.{sensor.tag}"] = float(bool(sensor.on))
        for salida in snap.outputs:
            valores[f"output.{salida.tag}"] = float(bool(salida.on))
            if salida.actual_tag:
                valores[f"output.real.{salida.actual_tag}"] = float(
                    bool(salida.actual))

        for tag, valor in valores.items():
            if self._last_digital.get(tag) != valor:
                self._store.enqueue_telemetry(tag, valor)
                self._last_digital[tag] = valor

        ahora = self._clock()
        if ahora - self._last_analog_at < self._period:
            return
        self._last_analog_at = ahora
        analogicos = {
            "servo.position": snap.servo.position,
            "servo.target": snap.servo.target,
            "servo.speed": snap.servo.speed,
            "servo.torque": snap.servo.torque,
        }
        for tag in ANALOG_TAGS:
            self._store.enqueue_telemetry(tag, float(analogicos[tag]))

    # ------------------------------------------------------------------
    # Modo, alarmas y ciclos
    # ------------------------------------------------------------------
    def _detect_mode(self, previo: MachineSnapshot | None,
                     actual: MachineSnapshot) -> None:
        if previo is None or previo.mode == actual.mode:
            return
        self._store.enqueue_event(
            "mode",
            target=actual.mode,
            detail=f"desde {previo.mode}",
        )

    def _detect_alarms(self, previo: MachineSnapshot | None,
                       actual: MachineSnapshot) -> None:
        anteriores = ({(a.tag, a.since) for a in previo.alarms}
                      if previo is not None else set())
        actuales = {(a.tag, a.since) for a in actual.alarms}
        for tag, since in actuales - anteriores:
            self._store.enqueue_event(
                "alarm_set",
                severity="critical",
                target=tag,
                detail=self._labels.get(tag, tag),
                value={"since": since},
            )
            if self._in_cycle:
                self._cycle["alarms"] += 1
        for tag, _since in anteriores - actuales:
            self._store.enqueue_event(
                "alarm_clear",
                severity="info",
                target=tag,
                detail=self._labels.get(tag, tag),
            )

    def _detect_cycle(self, snap: MachineSnapshot) -> None:
        ahora = self._wall_clock()
        if snap.in_reset:
            if self._in_cycle:
                self._close_cycle(
                    ahora, completed=self._cycle["alarms"] == 0)
            return

        if not self._in_cycle:
            self._in_cycle = True
            self._cycle = {
                "start": ahora,
                "max_wire": snap.step_wire,
                "max_grip": snap.step_grip,
                "alarms": 0,
                "moves": 0,
                "target": snap.servo.target,
            }
            return

        self._cycle["max_wire"] = max(self._cycle["max_wire"], snap.step_wire)
        self._cycle["max_grip"] = max(self._cycle["max_grip"], snap.step_grip)
        if self._cycle["target"] != snap.servo.target:
            self._cycle["moves"] += 1
            self._cycle["target"] = snap.servo.target

    def _close_cycle(self, fin: str | None, *, completed: bool,
                     detail: str | None = None) -> None:
        ciclo = self._cycle
        if not ciclo:
            self._in_cycle = False
            return
        self._store.enqueue_cycle(
            machine_id=self._machine_id,
            start_utc=ciclo["start"],
            end_utc=fin or self._wall_clock(),
            completed=completed,
            max_step_wire=ciclo["max_wire"],
            max_step_grip=ciclo["max_grip"],
            alarm_count=ciclo["alarms"],
            servo_moves=ciclo["moves"],
            detail=detail,
        )
        self._in_cycle = False
        self._cycle = {}
