"""Tests del colector: telemetria, alarmas, ciclos y auditoria."""

from __future__ import annotations

from pathlib import Path

from hmi.core.events import (
    EVENT_COMMAND,
    EVENT_CONNECTION,
    EVENT_CONTROL,
    EVENT_DATA,
    EVENT_ERROR,
)
from hmi.db.collector import TelemetryCollector
from hmi.logic import tags
from hmi.logic.machine import MachineModel

MODELO = MachineModel.from_json(
    Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")


class Clock:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value

    def advance(self, segundos: float) -> None:
        self.value += segundos


class Wall:
    def __init__(self) -> None:
        self.n = 0

    def __call__(self) -> str:
        self.n += 1
        return f"2026-01-01T00:00:{self.n:02d}.000Z"


class FakeStore:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self.cycles: list[dict] = []
        self.telemetry: list[tuple[str, float]] = []

    def enqueue_event(self, kind: str, **kwargs) -> bool:
        self.events.append({"kind": kind, **kwargs})
        return True

    def enqueue_cycle(self, **kwargs) -> bool:
        self.cycles.append(kwargs)
        return True

    def enqueue_telemetry(self, tag: str, value: float, ts=None) -> bool:
        self.telemetry.append((tag, value))
        return True

    def valores(self) -> dict[str, float]:
        return dict(self.telemetry)


class FakeRuntime:
    def __init__(self) -> None:
        self.listener = None

    def subscribe(self, listener) -> None:
        self.listener = listener

    def unsubscribe(self, listener) -> None:
        self.listener = None

    def emit(self, event: str, payload: object) -> None:
        if self.listener is not None:
            self.listener(event, payload)


def _montar(rate_hz: float = 0.1):
    store = FakeStore()
    runtime = FakeRuntime()
    clock = Clock()
    collector = TelemetryCollector(
        store, MODELO, rate_hz=rate_hz, clock=clock, wall_clock=Wall())
    collector.attach(runtime)
    return store, runtime, collector, clock


def test_digitales_solo_se_guardan_al_cambiar():
    store, runtime, _collector, _clock = _montar()

    runtime.emit(EVENT_DATA, {"B1": True})
    total = len(store.telemetry)
    assert store.valores()["sensor.B1"] == 1.0

    runtime.emit(EVENT_DATA, {"B1": True})
    assert len(store.telemetry) == total

    runtime.emit(EVENT_DATA, {"B1": False})
    assert store.valores()["sensor.B1"] == 0.0


def test_analogicos_respetan_la_frecuencia():
    store, runtime, _collector, clock = _montar(rate_hz=0.5)

    runtime.emit(EVENT_DATA, {"B1": False})
    total = len(store.telemetry)
    assert "servo.position" in store.valores()

    runtime.emit(EVENT_DATA, {"B1": False})
    assert len(store.telemetry) == total  # aun no toca el analogico

    clock.advance(3)
    runtime.emit(EVENT_DATA, {"B1": False})
    assert len(store.telemetry) > total


def test_alarmas_generan_eventos_de_alta_y_baja():
    store, runtime, _collector, _clock = _montar()

    runtime.emit(EVENT_DATA, {})
    runtime.emit(EVENT_DATA, {"SERVO_FAULT": True})
    assert any(e["kind"] == "alarm_set" and e["target"] == "SERVO_FAULT"
               for e in store.events)

    runtime.emit(EVENT_DATA, {})
    assert any(e["kind"] == "alarm_clear" and e["target"] == "SERVO_FAULT"
               for e in store.events)


def test_ciclo_agrega_pasos_alarmas_y_movimientos():
    store, runtime, _collector, _clock = _montar()

    runtime.emit(EVENT_DATA, {tags.PASO_ALAMBRE: 0, tags.PASO_PINZA: 0})
    runtime.emit(EVENT_DATA, {
        tags.PASO_ALAMBRE: 1, tags.SERVO_POS_TARGET: 1000})
    runtime.emit(EVENT_DATA, {
        tags.PASO_ALAMBRE: 80, tags.SERVO_POS_TARGET: 2000})
    runtime.emit(EVENT_DATA, {
        tags.PASO_ALAMBRE: 80, tags.SERVO_POS_TARGET: 2000})
    runtime.emit(EVENT_DATA, {
        tags.PASO_ALAMBRE: 0, tags.SERVO_POS_TARGET: 2000})

    assert len(store.cycles) == 1
    ciclo = store.cycles[0]
    assert ciclo["max_step_wire"] == 80
    assert ciclo["servo_moves"] == 1
    assert ciclo["alarm_count"] == 0
    assert ciclo["completed"] is True
    assert ciclo["detail"] is None


def test_alarma_durante_ciclo_lo_marca_incompleto():
    store, runtime, _collector, _clock = _montar()

    runtime.emit(EVENT_DATA, {tags.PASO_PINZA: 1})
    runtime.emit(EVENT_DATA, {tags.PASO_PINZA: 5, "SERVO_FAULT": True})
    runtime.emit(EVENT_DATA, {tags.PASO_PINZA: 0, "SERVO_FAULT": True})

    ciclo = store.cycles[0]
    assert ciclo["alarm_count"] == 1
    assert ciclo["completed"] is False


def test_cerrar_ciclo_abierto_en_parada():
    store, runtime, collector, _clock = _montar()

    runtime.emit(EVENT_DATA, {tags.PASO_ALAMBRE: 10})
    collector.close_open_cycle()

    assert store.cycles[0]["detail"] == "interrumpido"
    assert store.cycles[0]["completed"] is False
    assert collector is not None


def test_auditoria_de_comandos_mando_y_conexion():
    store, runtime, _collector, _clock = _montar()

    runtime.emit(EVENT_COMMAND, {
        "client_id": "movil", "action": "start", "params": {},
        "ok": False, "code": "no_control", "reason": "sin mando"})
    runtime.emit(EVENT_CONTROL, {
        "event": "released", "holder": "movil", "local": False})
    runtime.emit(EVENT_CONNECTION, False)

    kinds = [evento["kind"] for evento in store.events]
    assert "command" in kinds
    assert "lease" in kinds
    assert "connection" in kinds
    comando = next(e for e in store.events if e["kind"] == "command")
    assert comando["severity"] == "warning"
    assert comando["detail"] == "sin mando"


def test_errores_repetidos_se_atenuan():
    store, runtime, _collector, clock = _montar()

    runtime.emit(EVENT_ERROR, "timeout")
    runtime.emit(EVENT_ERROR, "timeout")
    assert len([e for e in store.events if e["kind"] == "error"]) == 1

    clock.advance(61)
    runtime.emit(EVENT_ERROR, "timeout")
    assert len([e for e in store.events if e["kind"] == "error"]) == 2
