"""Puente Qt sobre el nucleo de comunicaciones.

``ModbusWorker`` conserva la API publica historica (signals y metodos) que
usan ``hmi.main`` y ``MainWindow``, pero ya no posee el hilo ni el
adaptador: delega todo el trafico Modbus en ``hmi.core.MachineRuntime``.

Asi la misma comunicacion sirve al HMI de Qt y al servicio web sin que
haya nunca dos duenos del enlace con el PLC.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Signal

from hmi.comms.plc_adapter import PLCAdapter
from hmi.core.events import (
    EVENT_CONNECTION,
    EVENT_DATA,
    EVENT_ERROR,
    EVENT_PAUSED,
    EVENT_RAW,
)
from hmi.core.runtime import MachineRuntime

logger = logging.getLogger(__name__)


class ModbusWorker(QObject):
    """Adaptador Qt del ``MachineRuntime`` (un solo hilo para todo el PLC).

    Los eventos del nucleo llegan desde el hilo del actor; las signals se
    emiten desde ahi y Qt las entrega encoladas al hilo de la interfaz.
    """

    data_ready = Signal(dict)
    connection_status = Signal(bool)
    error_occurred = Signal(str)
    raw_data_ready = Signal(object)
    paused_changed = Signal(bool)

    def __init__(self, adapter: PLCAdapter | None = None, poll_interval_ms: int = 100,
                 reconnect_ms: int = 5000, parent=None,
                 runtime: MachineRuntime | None = None,
                 before_write: Callable[[], None] | None = None,
                 display_interval_ms: int = 0,
                 critical_tags: list[str] | None = None,
                 display_tags: list[str] | None = None):
        super().__init__(parent)
        self._reconnect_ms = max(50, int(reconnect_ms))
        self._before_write = before_write
        if runtime is None:
            if adapter is None:
                raise TypeError("ModbusWorker necesita adapter o runtime")
            runtime = MachineRuntime(
                adapter,
                poll_interval_ms=poll_interval_ms,
                reconnect_ms=self._reconnect_ms,
                display_interval_ms=display_interval_ms,
                critical_tags=critical_tags,
                display_tags=display_tags,
            )
        self._runtime = runtime
        self._runtime.subscribe(self._on_core_event)

    @property
    def runtime(self) -> MachineRuntime:
        """Runtime compartido (el HMI y la API web usan el mismo)."""
        return self._runtime

    # ------------------------------------------------------------------
    # Acceso al adaptador
    # ------------------------------------------------------------------
    @property
    def adapter(self) -> PLCAdapter:
        return self._runtime.adapter

    def is_connected(self) -> bool:
        """API publica: evita que la UI acceda a internals del adaptador."""
        return self._runtime.is_connected()

    # ------------------------------------------------------------------
    # API publica (thread-safe)
    # ------------------------------------------------------------------
    def configure(self, host: str, port: int, unit_id: int,
                  poll_interval_ms: int = 100) -> None:
        """Solicita cambiar la conexion; se aplica en el hilo del actor."""
        self._runtime.configure(host, port, unit_id, poll_interval_ms)

    def load_new_profile(self, profile_path: str) -> None:
        """Solicita cargar otro perfil; se aplica en el hilo del actor."""
        self._runtime.load_profile(profile_path)

    def enqueue_write(self, tag_name: str, value: Any) -> None:
        # El panel fisico reclama el mando antes de tocar nada, para que la
        # web vea quien manda realmente y no haya dos operadores a la vez.
        if self._before_write is not None:
            try:
                self._before_write()
            except Exception:  # noqa: BLE001 - nunca bloquea una escritura
                logger.exception("Error al reclamar el mando local")
        self._runtime.write(tag_name, value)

    def enqueue_raw_read(self, requests: list[dict]) -> None:
        self._runtime.raw_read(requests)

    def is_paused(self) -> bool:
        return self._runtime.is_paused()

    def set_paused(self, paused: bool) -> None:
        self._runtime.set_paused(paused)

    # ------------------------------------------------------------------
    # Ciclo de vida (nombres estilo QThread por compatibilidad)
    # ------------------------------------------------------------------
    def isRunning(self) -> bool:  # noqa: N802 - API historica de QThread
        return self._runtime.is_running()

    def start(self) -> None:
        self._runtime.start()

    def stop(self) -> None:
        # Margen suficiente para no cortar una reconexion en curso.
        self._runtime.stop(timeout=max(3.0, self._reconnect_ms / 1000.0 + 1.0))

    # ------------------------------------------------------------------
    # Puente de eventos
    # ------------------------------------------------------------------
    def _on_core_event(self, event: str, payload: Any) -> None:
        if event == EVENT_DATA:
            self.data_ready.emit(payload)
        elif event == EVENT_CONNECTION:
            self.connection_status.emit(bool(payload))
        elif event == EVENT_ERROR:
            self.error_occurred.emit(str(payload))
        elif event == EVENT_RAW:
            self.raw_data_ready.emit(payload)
        elif event == EVENT_PAUSED:
            self.paused_changed.emit(bool(payload))
