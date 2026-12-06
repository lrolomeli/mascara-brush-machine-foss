"""Tests de ``MachineRuntime``, la fachada del nucleo."""

from __future__ import annotations

from hmi.core.events import EVENT_DATA
from hmi.core.runtime import MachineRuntime

from core_fakes import FakeAdapter, Recorder, wait_until


def test_arranca_y_expone_snapshot():
    adapter = FakeAdapter()
    recorder = Recorder()
    runtime = MachineRuntime(adapter, poll_interval_ms=20, reconnect_ms=50)
    runtime.subscribe(recorder)

    runtime.start()
    try:
        assert wait_until(lambda: bool(recorder.of(EVENT_DATA)))
        assert runtime.is_running() is True
        assert runtime.is_connected() is True
        assert runtime.snapshot()["Paso_Alambre"] == 0
    finally:
        runtime.stop()

    assert runtime.is_running() is False


def test_write_y_raw_read_llegan_al_adaptador():
    adapter = FakeAdapter()
    runtime = MachineRuntime(adapter, poll_interval_ms=20, reconnect_ms=50)
    runtime.start()
    try:
        runtime.write("CMD_START", True)
        assert wait_until(lambda: ("CMD_START", True) in adapter.writes)

        future = runtime.raw_read([
            {"label": "Q0", "area": "coil", "address": 0, "count": 1},
        ])
        assert future.result(timeout=3)[0]["values"] == [0]
    finally:
        runtime.stop()


def test_start_es_idempotente():
    runtime = MachineRuntime(FakeAdapter(), poll_interval_ms=20, reconnect_ms=50)
    runtime.start()
    try:
        runtime.start()
        assert runtime.is_running() is True
    finally:
        runtime.stop()


def test_configurar_cambia_el_intervalo():
    adapter = FakeAdapter()
    runtime = MachineRuntime(adapter, poll_interval_ms=20, reconnect_ms=50)
    runtime.start()
    try:
        runtime.configure("10.0.0.9", 502, 1, 80).result(timeout=3)
        assert adapter.last_config == ("10.0.0.9", 502, 1)
        assert runtime.poll_interval_ms == 80
    finally:
        runtime.stop()


def test_pausa_no_desconecta():
    adapter = FakeAdapter()
    runtime = MachineRuntime(adapter, poll_interval_ms=20, reconnect_ms=50)
    runtime.start()
    try:
        assert wait_until(runtime.is_connected)
        runtime.set_paused(True)
        assert runtime.is_paused() is True
        assert runtime.is_connected() is True
    finally:
        runtime.stop()
