"""Actor de comunicacion con el PLC: un solo hilo, sin Qt.

El ``ModbusActor`` es el unico dueno del adaptador. Ninguna otra parte del
programa debe llamar a ``connect``/``read_all_inputs``/``write_tag``: las
peticiones se encolan y se ejecutan dentro de su hilo, que es la unica forma
segura de usar un cliente pymodbus.

Es el sucesor sin Qt de ``hmi.comms.modbus_worker.ModbusWorker``: mismo ciclo
de polling, misma reconexion y mismas colas, pero publicando eventos en un
``EventBus`` en lugar de signals de Qt.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from concurrent.futures import Future
from dataclasses import dataclass
from typing import Any

from hmi.comms.plc_adapter import PLCAdapter
from hmi.core.events import (
    EVENT_CONNECTION,
    EVENT_DATA,
    EVENT_ERROR,
    EVENT_PAUSED,
    EVENT_RAW,
    EventBus,
)

logger = logging.getLogger(__name__)

# Tipos de trabajo encolado.
_JOB_WRITE = "write"
_JOB_RAW = "raw"
_JOB_CONFIGURE = "configure"
_JOB_PROFILE = "profile"
_JOB_STOP = "stop"


@dataclass
class _Job:
    """Peticion pendiente de ejecutar en el hilo del actor."""

    kind: str
    payload: Any = None
    future: Future | None = None


class ModbusActor(threading.Thread):
    """Hilo unico que posee el adaptador PLC y ejecuta todo su trafico.

    API publica (segura desde cualquier hilo):

    - ``request_write(tag, value)``: encola una escritura.
    - ``request_raw_read(requests)``: encola lecturas crudas; devuelve un
      ``Future`` con la lista de resultados.
    - ``request_configure(...)`` / ``request_profile(path)``: cambian la
      conexion o el perfil dentro del hilo del actor.
    - ``set_paused(bool)``: detiene/reanuda el polling sin desconectar.
    - ``snapshot()``: ultimo diccionario de datos leido.
    - ``stop()``: termina el hilo y resuelve las peticiones pendientes.
    """

    def __init__(self, adapter: PLCAdapter, poll_interval_ms: int = 100,
                 reconnect_ms: int = 5000, bus: EventBus | None = None,
                 display_interval_ms: int = 0,
                 critical_tags: list[str] | None = None,
                 display_tags: list[str] | None = None):
        super().__init__(name="modbus-actor", daemon=True)
        self._adapter = adapter
        self._poll_interval_ms = max(10, int(poll_interval_ms))
        self._reconnect_ms = max(50, int(reconnect_ms))
        self._bus = bus if bus is not None else EventBus()
        if critical_tags and display_tags:
            self._critical_tags: list[str] | None = list(critical_tags)
            self._display_tags: list[str] | None = list(display_tags)
        else:
            self._critical_tags = None
            self._display_tags = None
        self._display_interval_ms = max(
            self._poll_interval_ms,
            int(display_interval_ms or self._poll_interval_ms))
        self._last_display = float("-inf")
        self._primed = False
        self._control_queue: queue.Queue[_Job] = queue.Queue()
        self._io_queue: queue.Queue[_Job] = queue.Queue()
        self._running = threading.Event()
        self._wake = threading.Event()
        self._paused = threading.Event()
        self._connected = False
        self._data_lock = threading.Lock()
        self._last_data: dict[str, bool | int] = {}

    # ------------------------------------------------------------------
    # Propiedades
    # ------------------------------------------------------------------
    @property
    def adapter(self) -> PLCAdapter:
        return self._adapter

    @property
    def bus(self) -> EventBus:
        return self._bus

    @property
    def poll_interval_ms(self) -> int:
        return self._poll_interval_ms

    # ------------------------------------------------------------------
    # API publica (thread-safe)
    # ------------------------------------------------------------------
    def request_write(self, tag_name: str, value: Any) -> None:
        """Encola una escritura de tag."""
        self._io_queue.put(_Job(_JOB_WRITE, (tag_name, value)))

    def request_raw_read(self, requests: list[dict]) -> Future:
        """Encola lecturas crudas y devuelve el futuro con los resultados."""
        future: Future = Future()
        self._io_queue.put(_Job(_JOB_RAW, list(requests), future))
        return future

    def request_configure(self, host: str, port: int, unit_id: int,
                          poll_interval_ms: int = 100) -> Future:
        """Cambia host/puerto/unit_id e intervalo de polling."""
        future: Future = Future()
        self._control_queue.put(
            _Job(_JOB_CONFIGURE, (host, port, unit_id, poll_interval_ms), future))
        return future

    def request_profile(self, profile_path: str) -> Future:
        """Carga otro perfil PLC."""
        future: Future = Future()
        self._control_queue.put(_Job(_JOB_PROFILE, profile_path, future))
        return future

    def is_paused(self) -> bool:
        return self._paused.is_set()

    def set_paused(self, paused: bool) -> None:
        if paused == self._paused.is_set():
            return
        if paused:
            self._paused.set()
        else:
            self._paused.clear()
        self._bus.emit(EVENT_PAUSED, paused)

    def is_connected(self) -> bool:
        """Ultimo estado de conexion conocido (cache del hilo del actor)."""
        return self._connected

    def is_running(self) -> bool:
        return self._running.is_set() and self.is_alive()

    def snapshot(self) -> dict[str, bool | int]:
        """Ultimo diccionario de datos leido del PLC."""
        with self._data_lock:
            return dict(self._last_data)

    def stop(self, timeout: float = 5.0) -> None:
        """Solicita el fin del hilo y espera a que termine."""
        self._running.clear()
        if not self.is_alive():
            self._fail_pending()
            return
        self._wake.set()
        self._control_queue.put(_Job(_JOB_STOP))
        self.join(timeout)
        if self.is_alive():
            logger.warning("El actor Modbus no termino en %.1f s", timeout)

    # ------------------------------------------------------------------
    # Bucle del hilo
    # ------------------------------------------------------------------
    def run(self) -> None:
        self._running.set()
        logger.info("ModbusActor iniciado (poll=%dms)", self._poll_interval_ms)

        while self._running.is_set():
            self._drain_control()
            if not self._running.is_set():
                break

            if not self._ensure_connected():
                continue

            self._drain_io()
            if not self._running.is_set():
                break

            if not self._paused.is_set():
                if not self._primed:
                    # Primera lectura completa para que las vistas no vean
                    # valores a cero mientras llega el grupo de visualizacion.
                    self._poll_group(None)
                    self._last_display = time.monotonic()
                    self._primed = True
                else:
                    self._poll_group(self._critical_tags)
                    ahora = time.monotonic()
                    if (self._display_tags is not None
                            and ahora - self._last_display
                            >= self._display_interval_ms / 1000.0):
                        self._poll_group(self._display_tags)
                        self._last_display = ahora

            self._sleep_ms(self._poll_interval_ms)

        self._shutdown()

    def _drain_control(self) -> None:
        """Aplica cambios de conexion/perfil (tambien sin PLC conectado)."""
        while True:
            try:
                job = self._control_queue.get_nowait()
            except queue.Empty:
                return
            if job.kind == _JOB_STOP:
                self._running.clear()
                return
            try:
                if job.kind == _JOB_CONFIGURE:
                    host, port, unit_id, poll_ms = job.payload
                    set_connection = getattr(self._adapter, "set_connection", None)
                    if set_connection is None:
                        raise NotImplementedError(
                            "El adaptador no soporta set_connection")
                    set_connection(host, port, unit_id)
                    self._poll_interval_ms = max(10, int(poll_ms))
                    self._set_connected(False)
                    logger.info("Conexion reconfigurada: %s:%d", host, port)
                elif job.kind == _JOB_PROFILE:
                    self._adapter.load_profile(job.payload)
                    perfil = getattr(self._adapter, "profile", None)
                    logger.info("Perfil PLC cargado: %s",
                                getattr(perfil, "name", job.payload))
                self._resolve(job, None)
            except Exception as exc:  # noqa: BLE001 - se reporta al cliente
                logger.error("Error aplicando %s: %s", job.kind, exc)
                self._reject(job, exc)

    def _drain_io(self) -> None:
        """Ejecuta escrituras y lecturas crudas pendientes."""
        while True:
            try:
                job = self._io_queue.get_nowait()
            except queue.Empty:
                return
            if job.kind == _JOB_WRITE:
                self._run_write(*job.payload)
            elif job.kind == _JOB_RAW:
                self._run_raw_read(job)

    def _run_write(self, tag_name: str, value: Any) -> None:
        try:
            ok = self._adapter.write_tag(tag_name, value)
        except Exception as exc:  # noqa: BLE001 - tag inexistente o PLC caido
            logger.error("Error escribiendo %s: %s", tag_name, exc)
            self._bus.emit(EVENT_ERROR,
                           f"Tag no valido para el perfil activo: {tag_name}")
            return
        if not ok:
            self._bus.emit(EVENT_ERROR, f"Error escribiendo {tag_name}")

    def _run_raw_read(self, job: _Job) -> None:
        read_raw = getattr(self._adapter, "read_raw", None)
        results: list[dict] = []
        for item in job.payload:
            if read_raw is None:
                results.append({**item, "values": [],
                                "error": "El adaptador no soporta lecturas crudas"})
                continue
            try:
                values = read_raw(item["area"], int(item["address"]),
                                  int(item.get("count", 1)))
                results.append({**item, "values": values, "error": ""})
            except Exception as exc:  # noqa: BLE001 - se devuelve por item
                logger.error("Error lectura raw %s: %s", item, exc)
                results.append({**item, "values": [], "error": str(exc)})
        self._bus.emit(EVENT_RAW, results)
        self._resolve(job, results)

    def _ensure_connected(self) -> bool:
        if self._adapter.is_connected():
            self._set_connected(True)
            return True
        try:
            connected = self._adapter.connect()
        except Exception as exc:  # noqa: BLE001 - se reintenta en el bucle
            logger.error("Error conectando al PLC: %s", exc)
            self._bus.emit(EVENT_ERROR, str(exc))
            connected = False
        self._set_connected(connected)
        if not connected:
            logger.warning("Sin conexion al PLC; reintento en %d ms",
                           self._reconnect_ms)
            self._sleep_ms(self._reconnect_ms)
        return connected

    def _poll_group(self, names: list[str] | None) -> None:
        try:
            if names is None:
                data = self._adapter.read_all_inputs()
            else:
                data = self._adapter.read_tags(names)
        except Exception as exc:  # noqa: BLE001 - se desconecta y reintenta
            logger.error("Error en ciclo de lectura: %s", exc)
            self._bus.emit(EVENT_ERROR, str(exc))
            try:
                self._adapter.disconnect()
            except Exception:  # noqa: BLE001
                logger.debug("Fallo al desconectar tras error", exc_info=True)
            self._set_connected(False)
            return
        with self._data_lock:
            self._last_data.update(data)
            merged = dict(self._last_data)
        self._bus.emit(EVENT_DATA, merged)

    def _set_connected(self, connected: bool) -> None:
        """Publica el estado de conexion solo cuando cambia."""
        if connected == self._connected:
            return
        self._connected = connected
        self._bus.emit(EVENT_CONNECTION, connected)

    def _sleep_ms(self, ms: int) -> None:
        """Espera interrumpible: ``stop()`` la corta de inmediato."""
        if ms <= 0:
            return
        deadline = time.monotonic() + ms / 1000.0
        while self._running.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            self._wake.wait(remaining)
            if self._wake.is_set():
                return

    def _shutdown(self) -> None:
        self._fail_pending()
        try:
            self._adapter.disconnect()
        except Exception:  # noqa: BLE001
            logger.debug("Fallo al desconectar al parar", exc_info=True)
        self._set_connected(False)
        self._running.clear()
        logger.info("ModbusActor detenido")

    def _fail_pending(self) -> None:
        """Resuelve con error las peticiones que ya no se van a ejecutar."""
        error = RuntimeError("El actor Modbus se ha detenido")
        for work_queue in (self._control_queue, self._io_queue):
            while True:
                try:
                    job = work_queue.get_nowait()
                except queue.Empty:
                    break
                self._reject(job, error)

    @staticmethod
    def _resolve(job: _Job, value: Any) -> None:
        if job.future is not None and not job.future.done():
            job.future.set_result(value)

    @staticmethod
    def _reject(job: _Job, error: BaseException) -> None:
        if job.future is not None and not job.future.done():
            job.future.set_exception(error)
