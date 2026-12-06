"""Test del puente Qt: datos, lecturas raw, pausa y afinidad de hilo."""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.comms.modbus_worker import ModbusWorker  # noqa: E402
from PySide6.QtCore import QCoreApplication  # noqa: E402


class FakeAdapter:
    """Adaptador minimo en memoria."""

    def __init__(self) -> None:
        self._connected = False
        self.writes: list[tuple[str, object]] = []

    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def read_all_inputs(self) -> dict:
        return {"S8": False, "Paso_Alambre": 0}

    def write_tag(self, name: str, value: object) -> bool:
        self.writes.append((name, value))
        return True

    def read_raw(self, area: str, address: int, count: int = 1):
        return [42] * count


def _esperar(app: QCoreApplication, condicion, timeout: float = 3.0) -> bool:
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        app.processEvents()
        if condicion():
            return True
        time.sleep(0.01)
    app.processEvents()
    return condicion()


def main() -> int:
    app = QCoreApplication.instance() or QCoreApplication(sys.argv)
    worker = ModbusWorker(FakeAdapter(), poll_interval_ms=20, reconnect_ms=50)

    datos: list = []
    raw: list = []
    conexiones: list = []
    pausas: list = []
    hilos: list[str] = []

    worker.data_ready.connect(datos.append)
    worker.data_ready.connect(
        lambda _data: hilos.append(threading.current_thread().name))
    worker.raw_data_ready.connect(raw.append)
    worker.connection_status.connect(conexiones.append)
    worker.paused_changed.connect(pausas.append)

    worker.start()
    try:
        assert _esperar(app, lambda: bool(datos)), "sin data_ready"
        assert _esperar(app, lambda: True in conexiones), "sin connection_status"
        assert worker.is_connected() is True
        assert worker.isRunning() is True

        # La UI solo puede tocar widgets desde el hilo grafico.
        assert hilos and hilos[0] == "MainThread", f"slot en {hilos[:1]}"

        worker.enqueue_write("CMD_START", True)
        assert _esperar(app, lambda: ("CMD_START", True) in worker.adapter.writes)

        worker.enqueue_raw_read([
            {"label": "VW420", "area": "holding", "address": 310,
             "count": 1, "dtype": "word"},
            {"label": "VD116", "area": "holding", "address": 158,
             "count": 2, "dtype": "dword"},
        ])
        assert _esperar(app, lambda: bool(raw)), "sin raw_data_ready"
        assert len(raw[0]) == 2
        assert raw[0][0]["values"] == [42]
        assert raw[0][1]["values"] == [42, 42]

        worker.set_paused(True)
        assert worker.is_paused() is True
        assert _esperar(app, lambda: pausas[-1:] == [True])
        worker.set_paused(False)
        assert worker.is_paused() is False
        assert _esperar(app, lambda: pausas[-1:] == [False])
    finally:
        worker.stop()

    assert worker.isRunning() is False

    # El panel fisico reclama el mando antes de cada escritura.
    reclamos: list[int] = []
    panel = ModbusWorker(FakeAdapter(), before_write=lambda: reclamos.append(1))
    panel.enqueue_write("CMD_START", True)
    assert reclamos == [1]

    print("[OK] puente Qt: datos, raw, escritura, pausa e hilo grafico")
    print("TEST WORKER RAW PASADO CORRECTAMENTE")
    del app
    return 0


if __name__ == "__main__":
    sys.exit(main())
