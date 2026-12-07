"""Fachada del nucleo: un actor Modbus y su bus de eventos.

``MachineRuntime`` es el punto de entrada unico al PLC para cualquier
cliente (interfaz Qt, servicio web, consola de mantenimiento). Esconde el
hecho de que todo el trafico ocurre en un hilo aparte.
"""

from __future__ import annotations

from concurrent.futures import Future
from typing import Any

from hmi.comms.plc_adapter import PLCAdapter
from hmi.core.events import EventBus, EventListener
from hmi.core.poller import ModbusActor


class MachineRuntime:
    """Ciclo de vida del enlace PLC + API para clientes.

    Ejemplo::

        runtime = MachineRuntime(adapter)
        runtime.subscribe(mi_listener)
        runtime.start()
        runtime.write("CMD_START", True)
        ...
        runtime.stop()
    """

    def __init__(self, adapter: PLCAdapter, poll_interval_ms: int = 100,
                 reconnect_ms: int = 5000, display_interval_ms: int = 0,
                 critical_tags: list[str] | None = None,
                 display_tags: list[str] | None = None):
        self._bus = EventBus()
        self._actor = ModbusActor(
            adapter,
            poll_interval_ms=poll_interval_ms,
            reconnect_ms=reconnect_ms,
            bus=self._bus,
            display_interval_ms=display_interval_ms,
            critical_tags=critical_tags,
            display_tags=display_tags,
        )

    # ------------------------------------------------------------------
    # Propiedades
    # ------------------------------------------------------------------
    @property
    def adapter(self) -> PLCAdapter:
        return self._actor.adapter

    @property
    def bus(self) -> EventBus:
        return self._bus

    @property
    def poll_interval_ms(self) -> int:
        return self._actor.poll_interval_ms

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    def start(self) -> None:
        """Arranca el hilo del actor (idempotente)."""
        if self._actor.is_alive():
            return
        self._actor.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Detiene el actor y resuelve las peticiones pendientes."""
        self._actor.stop(timeout)

    def is_running(self) -> bool:
        return self._actor.is_running()

    def is_connected(self) -> bool:
        return self._actor.is_connected()

    # ------------------------------------------------------------------
    # Eventos
    # ------------------------------------------------------------------
    def subscribe(self, listener: EventListener) -> None:
        self._bus.subscribe(listener)

    def unsubscribe(self, listener: EventListener) -> None:
        self._bus.unsubscribe(listener)

    def snapshot(self) -> dict[str, bool | int]:
        """Ultimo diccionario de datos leido del PLC."""
        return self._actor.snapshot()

    # ------------------------------------------------------------------
    # Comandos
    # ------------------------------------------------------------------
    def write(self, tag_name: str, value: Any) -> None:
        """Encola una escritura de tag (comandos, parametros, forzado...)."""
        self._actor.request_write(tag_name, value)

    def raw_read(self, requests: list[dict]) -> Future:
        """Encola lecturas crudas (pestana Diagnostico) y devuelve el futuro."""
        return self._actor.request_raw_read(requests)

    def configure(self, host: str, port: int, unit_id: int,
                  poll_interval_ms: int = 100) -> Future:
        """Cambia la conexion del PLC sin reiniciar el proceso."""
        return self._actor.request_configure(host, port, unit_id, poll_interval_ms)

    def load_profile(self, profile_path: str) -> Future:
        """Carga un perfil PLC nuevo."""
        return self._actor.request_profile(profile_path)

    def set_paused(self, paused: bool) -> None:
        """Pausa o reanuda el polling (no desconecta)."""
        self._actor.set_paused(paused)

    def is_paused(self) -> bool:
        return self._actor.is_paused()
