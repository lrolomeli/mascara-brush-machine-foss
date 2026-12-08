"""Estado de maquina derivado del dict crudo del PLC, sin Qt.

Convierte el diccionario de tags de cada ciclo en un estado interpretado y
serializable: modo, pasos, sensores, salidas, servo y alarmas con su hora
de aparicion. Es la base del JSON que consumira la interfaz web y de las
validaciones de permisos del servidor.

Las reglas de modo replican ``hmi.logic.machine_mode`` pero sin Qt, para
que el nucleo pueda ejecutarse como servicio.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime

from hmi.logic import tags
from hmi.logic.machine import MachineModel
from hmi.logic.presenters import (
    outputs_state,
    sensors_state,
    servo_status,
    steps_state,
)
from hmi.logic.view_models import OutputItem, SensorItem, ServoStatus

MODE_MANUAL = "MANUAL"
MODE_AUTOMATIC = "AUTOMATIC"

# ``MACHINE_STATE`` usa este valor para indicar modo manual cuando el PLC no
# publica ``MODE_MANUAL`` (misma convencion que el HMI Qt).
_STATE_MANUAL = 4


@dataclass(frozen=True)
class AlarmState:
    tag: str
    label: str
    since: str          # ISO 8601, para la base de datos
    time: str           # HH:MM:SS, para la pantalla


@dataclass(frozen=True)
class MachineSnapshot:
    """Foto inmutable del estado de la maquina."""

    connected: bool = False
    mode: str = MODE_MANUAL
    in_reset: bool = True
    continuous: bool = False
    step_mode: bool = False
    debug: bool = False
    debug_enabled: bool = True
    step_wire: int = 0
    step_grip: int = 0
    step_sub3: int = 0
    sub_id: int = 0
    sensors: list[SensorItem] = field(default_factory=list)
    outputs: list[OutputItem] = field(default_factory=list)
    servo: ServoStatus = field(default_factory=ServoStatus)
    servo_fault: bool = False
    alarms: list[AlarmState] = field(default_factory=list)
    updated_at: float | None = None

    @property
    def is_manual(self) -> bool:
        return self.mode == MODE_MANUAL

    def to_dict(self) -> dict:
        """Estado listo para JSON (API/web)."""
        return {
            "connected": self.connected,
            "mode": self.mode,
            "in_reset": self.in_reset,
            "continuous": self.continuous,
            "step_mode": self.step_mode,
            "debug": self.debug,
            "debug_enabled": self.debug_enabled,
            "steps": {
                "wire": self.step_wire,
                "grip": self.step_grip,
                "sub3": self.step_sub3,
                "sub": self.sub_id,
            },
            "sensors": [asdict(item) for item in self.sensors],
            "outputs": [asdict(item) for item in self.outputs],
            "servo": asdict(self.servo),
            "servo_fault": self.servo_fault,
            "alarms": [asdict(alarm) for alarm in self.alarms],
            "updated_at": self.updated_at,
        }


class MachineState:
    """Mantiene el ultimo estado interpretado a partir de los tags crudos."""

    def __init__(self, model: MachineModel,
                 clock: Callable[[], float] = time.monotonic,
                 wall_clock: Callable[[], datetime] = datetime.now):
        self._model = model
        self._clock = clock
        self._wall_clock = wall_clock
        self._lock = threading.RLock()
        self._connected = False
        self._data: dict = {}
        self._has_data = False
        self._alarm_since: dict[str, datetime] = {}
        self._alarms: list[AlarmState] = []
        self._snapshot = MachineSnapshot(updated_at=None)

    @property
    def model(self) -> MachineModel:
        return self._model

    @property
    def snapshot(self) -> MachineSnapshot:
        with self._lock:
            return self._snapshot

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._connected

    def set_connected(self, connected: bool) -> MachineSnapshot:
        """Actualiza el estado de conexion (evento del nucleo)."""
        with self._lock:
            self._connected = bool(connected)
            self._rebuild()
            return self._snapshot

    def update(self, data: dict) -> MachineSnapshot:
        """Procesa un ciclo de datos del PLC."""
        with self._lock:
            self._data = dict(data)
            self._has_data = True
            self._sync_alarms()
            self._rebuild()
            return self._snapshot

    # ------------------------------------------------------------------
    # Interno
    # ------------------------------------------------------------------
    def _rebuild(self) -> None:
        data = self._data
        pasos = steps_state(data) if data else None
        wire = pasos.wire if pasos else 0
        grip = pasos.grip if pasos else 0
        sub3 = pasos.sub3 if pasos else 0
        sub_id = pasos.sub_id if pasos else 0
        continuous = bool(data.get(tags.S4_CONTINUOUS, False))
        self._snapshot = MachineSnapshot(
            connected=self._connected,
            mode=self._mode(data),
            in_reset=(wire == 0 and grip == 0 and sub3 == 0),
            continuous=continuous,
            step_mode=bool(data.get(tags.MODE_STEP, False)),
            debug=bool(data.get(tags.MODE_DEBUG, False)),
            debug_enabled=not continuous,
            step_wire=wire,
            step_grip=grip,
            step_sub3=sub3,
            sub_id=sub_id,
            sensors=sensors_state(data, self._model.sensor_items),
            outputs=outputs_state(data, self._model.outputs),
            servo=servo_status(data),
            servo_fault=bool(data.get(tags.SERVO_FAULT, False)),
            alarms=self._alarms,
            updated_at=self._clock() if self._has_data else None,
        )

    def _mode(self, data: dict) -> str:
        if tags.MODE_MANUAL in data:
            manual = bool(data[tags.MODE_MANUAL])
        else:
            state = data.get(tags.MACHINE_STATE)
            if state is None:
                manual = self._snapshot.is_manual
            else:
                manual = int(state) == _STATE_MANUAL
        return MODE_MANUAL if manual else MODE_AUTOMATIC

    def _sync_alarms(self) -> None:
        activas = {
            alarm.tag: alarm.label
            for alarm in self._model.alarms
            if self._data.get(alarm.tag, False)
        }
        ahora = self._wall_clock()
        for tag in list(self._alarm_since):
            if tag not in activas:
                del self._alarm_since[tag]
        for tag in activas:
            self._alarm_since.setdefault(tag, ahora)
        self._alarms = [
            AlarmState(
                tag=tag,
                label=label,
                since=self._alarm_since[tag].isoformat(timespec="seconds"),
                time=self._alarm_since[tag].strftime("%H:%M:%S"),
            )
            for tag, label in activas.items()
        ]
