"""Nucleo del HMI: enlace con el PLC y ciclo de polling, sin Qt.

Este paquete permite ejecutar la maquina sin interfaz grafica (servicio
web, consola, tests). La UI Qt se conecta a traves de
``hmi.comms.modbus_worker``, que actua como puente de eventos.

Regla: **nada de PySide6 aqui**. Hay un test que lo verifica.
"""

from __future__ import annotations

from hmi.core.events import (
    EVENT_COMMAND,
    EVENT_CONNECTION,
    EVENT_CONTROL,
    EVENT_DATA,
    EVENT_ERROR,
    EVENT_PAUSED,
    EVENT_RAW,
    EventBus,
    EventListener,
)
from hmi.core.instance_lock import InstanceLock
from hmi.core.lease import LeaseManager, LeaseStatus, TakeResult
from hmi.core.poller import ModbusActor
from hmi.core.runtime import MachineRuntime
from hmi.core.service import (
    PUBLIC_ACTIONS,
    CommandRejected,
    ControlPolicy,
    MachineService,
)
from hmi.core.state import (
    MODE_AUTOMATIC,
    MODE_MANUAL,
    AlarmState,
    MachineSnapshot,
    MachineState,
)

__all__ = [
    "EVENT_COMMAND",
    "EVENT_CONNECTION",
    "EVENT_CONTROL",
    "EVENT_DATA",
    "EVENT_ERROR",
    "EVENT_PAUSED",
    "EVENT_RAW",
    "MODE_AUTOMATIC",
    "MODE_MANUAL",
    "PUBLIC_ACTIONS",
    "AlarmState",
    "CommandRejected",
    "ControlPolicy",
    "EventBus",
    "EventListener",
    "InstanceLock",
    "LeaseManager",
    "LeaseStatus",
    "MachineRuntime",
    "MachineService",
    "MachineSnapshot",
    "MachineState",
    "ModbusActor",
    "TakeResult",
]
