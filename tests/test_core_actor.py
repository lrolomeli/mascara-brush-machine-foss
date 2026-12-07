"""Tests del actor Modbus del nucleo (sin Qt)."""

from __future__ import annotations

import threading
import time

import pytest
from hmi.core.events import (
    EVENT_CONNECTION,
    EVENT_DATA,
    EVENT_RAW,
    EventBus,
)
from hmi.core.poller import ModbusActor

from core_fakes import FakeAdapter, Recorder, wait_until


@pytest.fixture
def actor():
    """Actor arrancado con adaptador falso y grabador de eventos."""
    adapter = FakeAdapter()
    recorder = Recorder()
    bus = EventBus()
    bus.subscribe(recorder)
    act = ModbusActor(adapter, poll_interval_ms=20, reconnect_ms=50, bus=bus)
    act.start()
    try:
        yield act, adapter, recorder
    finally:
        act.stop()


def test_publica_datos_y_conexion(actor):
    act, _adapter, recorder = actor

    assert recorder.wait_for(EVENT_DATA)
    assert recorder.of(EVENT_CONNECTION) == [True]
    assert act.is_connected() is True
    assert act.snapshot()["Paso_Alambre"] == 0


def test_ejecuta_escrituras_en_su_propio_hilo(actor):
    act, adapter, _recorder = actor

    act.request_write("CMD_START", True)

    assert wait_until(lambda: ("CMD_START", True) in adapter.writes)
    assert adapter.write_thread == "modbus-actor"


def test_aplica_configuracion_en_su_propio_hilo(actor):
    act, adapter, _recorder = actor

    act.request_configure("10.0.0.5", 1502, 1, 50).result(timeout=3)

    assert adapter.last_config == ("10.0.0.5", 1502, 1)
    assert adapter.config_thread == "modbus-actor"
    assert act.poll_interval_ms == 50


def test_carga_de_perfil_en_su_propio_hilo(actor):
    act, adapter, _recorder = actor

    act.request_profile("config/plc_profiles/generic_kinco.json").result(timeout=3)

    assert adapter.profile_path == "config/plc_profiles/generic_kinco.json"


def test_lectura_raw_devuelve_futuro_con_resultados(actor):
    act, adapter, recorder = actor

    future = act.request_raw_read([
        {"label": "VW100", "area": "holding", "address": 150, "count": 2},
    ])
    results = future.result(timeout=3)

    assert results[0]["values"] == [150, 150]
    assert results[0]["error"] == ""
    assert adapter.raw_reads == [("holding", 150, 2)]
    assert recorder.of(EVENT_RAW)[0][0]["label"] == "VW100"


def test_pausa_detiene_el_polling(actor):
    act, adapter, recorder = actor

    assert recorder.wait_for(EVENT_DATA)
    act.set_paused(True)
    assert act.is_paused() is True

    time.sleep(0.05)
    antes = adapter.reads
    time.sleep(0.15)

    assert adapter.reads - antes <= 1


def test_reconecta_tras_fallo_de_lectura(actor):
    act, adapter, recorder = actor

    assert recorder.wait_for(EVENT_DATA)
    adapter.fail_reads = True

    assert wait_until(lambda: False in recorder.of(EVENT_CONNECTION))
    adapter.fail_reads = False
    assert wait_until(lambda: True in recorder.of(EVENT_CONNECTION)[1:])


def test_errores_de_lectura_publican_evento_error(actor):
    act, adapter, recorder = actor

    assert recorder.wait_for(EVENT_DATA)
    adapter.fail_reads = True

    assert recorder.wait_for("error")


def test_stop_termina_el_hilo():
    act = ModbusActor(FakeAdapter(), poll_interval_ms=20, reconnect_ms=50)
    act.start()
    assert wait_until(act.is_connected)

    act.stop()

    assert act.is_alive() is False
    assert act.is_connected() is False


def test_stop_sin_arrancar_resuelve_peticiones_pendientes():
    act = ModbusActor(FakeAdapter())
    future = act.request_raw_read([
        {"area": "holding", "address": 1, "count": 1},
    ])

    act.stop()

    with pytest.raises(RuntimeError):
        future.result(timeout=1)


class SplitAdapter:
    """Adaptador que registra lecturas por grupo."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._connected = False
        self.calls: list[tuple[str, ...]] = []

    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._connected = False

    def is_connected(self) -> bool:
        return self._connected

    def read_tags(self, names: list[str]) -> dict:
        with self._lock:
            self.calls.append(tuple(names))
        return {name: 1 for name in names}

    def read_all_inputs(self) -> dict:
        with self._lock:
            self.calls.append(("ALL",))
        return {"ALL": 1}

    def write_tag(self, name: str, value: object) -> bool:
        return True

    def read_raw(self, area: str, address: int, count: int = 1) -> list:
        return [0] * count

    def set_connection(self, host: str, port: int, unit_id: int) -> None:
        pass

    def load_profile(self, path) -> None:
        pass


def test_polling_separado_fusiona_critico_y_visualizacion():
    adapter = SplitAdapter()
    recorder = Recorder()
    bus = EventBus()
    bus.subscribe(recorder)
    critico = ["H8", "VW120"]
    visual = ["S8", "Y1"]

    act = ModbusActor(
        adapter, poll_interval_ms=20, reconnect_ms=50, bus=bus,
        display_interval_ms=200,
        critical_tags=critico,
        display_tags=visual,
    )
    act.start()
    try:
        assert wait_until(
            lambda: any("H8" in datos and "S8" in datos
                        for datos in recorder.of(EVENT_DATA)),
            timeout=2.0,
        )
        assert act.snapshot()["H8"] == 1
        assert act.snapshot()["S8"] == 1

        def cuenta(grupo: tuple[str, ...]) -> int:
            return sum(1 for llamada in adapter.calls if llamada == grupo)

        assert wait_until(lambda: cuenta(tuple(critico)) >= 4, timeout=2.0)
        assert cuenta(tuple(critico)) > cuenta(tuple(visual))
        # La primera lectura es completa para no pintar valores a cero.
        assert adapter.calls.count(("ALL",)) == 1
    finally:
        act.stop()
