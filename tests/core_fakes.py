"""Dobles de prueba compartidos por los tests del nucleo.

No es un fichero de test (pytest solo recoge ``test_*.py``).
"""

from __future__ import annotations

import threading
import time
from typing import Any


class FakeAdapter:
    """Adaptador en memoria con la interfaz publica de ``PLCAdapter``."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._connected = False
        self.writes: list[tuple[str, Any]] = []
        self.raw_reads: list[tuple[str, int, int]] = []
        self.connect_calls = 0
        self.reads = 0
        self.last_config: tuple[str, int, int] | None = None
        self.config_thread: str | None = None
        self.write_thread: str | None = None
        self.profile_path: Any = None
        self.fail_reads = False

    # --- conexion ---
    def connect(self) -> bool:
        with self._lock:
            self._connected = True
            self.connect_calls += 1
        return True

    def disconnect(self) -> None:
        with self._lock:
            self._connected = False

    def is_connected(self) -> bool:
        with self._lock:
            return self._connected

    # --- lectura ---
    def read_all_inputs(self) -> dict[str, bool | int]:
        with self._lock:
            self.reads += 1
            should_fail = self.fail_reads
        if should_fail:
            raise ConnectionError("PLC simulado caido")
        return {"S8": False, "Paso_Alambre": 0}

    def read_raw(self, area: str, address: int, count: int = 1) -> list[int]:
        with self._lock:
            self.raw_reads.append((area, address, count))
        return [address] * count

    # --- escritura ---
    def write_tag(self, name: str, value: Any) -> bool:
        with self._lock:
            self.writes.append((name, value))
            self.write_thread = threading.current_thread().name
        return True

    # --- configuracion ---
    def set_connection(self, host: str, port: int, unit_id: int) -> None:
        with self._lock:
            self.last_config = (host, port, unit_id)
            self.config_thread = threading.current_thread().name
            self._connected = False

    def load_profile(self, path: Any) -> None:
        with self._lock:
            self.profile_path = path


class Recorder:
    """Suscriptor del bus que guarda los eventos para poder consultarlos."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: list[tuple[str, Any]] = []
        self._changed = threading.Event()

    def __call__(self, name: str, payload: Any) -> None:
        with self._lock:
            self._events.append((name, payload))
        self._changed.set()

    def of(self, name: str) -> list[Any]:
        with self._lock:
            return [payload for event, payload in self._events if event == name]

    def names(self) -> list[str]:
        with self._lock:
            return [event for event, _ in self._events]

    def wait_for(self, name: str, timeout: float = 3.0) -> bool:
        """Espera a que llegue al menos un evento con ese nombre."""
        return wait_until(lambda: bool(self.of(name)), timeout)


def wait_until(condition, timeout: float = 3.0) -> bool:
    """Espera activa con tope de tiempo; evita sleeps fijos en los tests."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()
