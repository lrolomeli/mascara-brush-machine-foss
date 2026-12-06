"""Bus de eventos del nucleo, sin dependencias de Qt.

El actor Modbus publica aqui todo lo que ocurre (datos de cada ciclo,
cambios de conexion, errores, lecturas crudas...). Cualquier cliente
-interfaz Qt, servicio web o consola- se suscribe y traduce los eventos a
su propio mecanismo (signals de Qt, WebSocket, log...).

Los suscriptores se invocan desde el hilo del actor, nunca desde el hilo
del cliente. Si el receptor toca una UI, debe reenviar el evento a su hilo
grafico; el puente Qt lo hace emitiendo signals.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

# Nombres de evento. Se usan cadenas para que un cliente pueda filtrar sin
# importar constantes, pero estas son la referencia.
EVENT_DATA = "data"              # dict[tag, valor] de cada ciclo de polling
EVENT_CONNECTION = "connection"  # bool: PLC en linea / sin conexion
EVENT_ERROR = "error"            # str: error de comunicacion o de tag
EVENT_RAW = "raw"                # list[dict]: resultado de lecturas crudas
EVENT_PAUSED = "paused"          # bool: polling pausado / reanudado
EVENT_COMMAND = "command"        # dict: auditoria de comando (ok/rechazo)
EVENT_CONTROL = "control"        # dict: cambios de mando (lease)

EventListener = Callable[[str, Any], None]


class EventBus:
    """Reparto de eventos a suscriptores, seguro entre hilos."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._listeners: list[EventListener] = []

    def subscribe(self, listener: EventListener) -> None:
        """Registra un suscriptor (idempotente)."""
        with self._lock:
            if listener not in self._listeners:
                self._listeners.append(listener)

    def unsubscribe(self, listener: EventListener) -> None:
        """Elimina un suscriptor; no falla si no estaba registrado."""
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def emit(self, event: str, payload: Any = None) -> None:
        """Publica un evento. Un suscriptor roto no afecta a los demas."""
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            try:
                listener(event, payload)
            except Exception:  # noqa: BLE001 - el bus nunca debe caerse
                logger.exception("Error en suscriptor del bus (%s)", event)
