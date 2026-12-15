"""Tests del estado de maquina sin Qt."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from hmi.core.state import MODE_AUTOMATIC, MODE_MANUAL, MachineState
from hmi.logic import tags
from hmi.logic.machine import MachineModel

MODELO = MachineModel.from_json(
    Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")


class FakeWallClock:
    def __init__(self, start: datetime = datetime(2026, 1, 1, 8, 0, 0)):
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def crear() -> tuple[MachineState, FakeWallClock]:
    reloj = FakeWallClock()
    estado = MachineState(MODELO, clock=lambda: 123.0, wall_clock=reloj)
    return estado, reloj


def test_estado_inicial_en_reset_y_manual():
    estado, _reloj = crear()
    snapshot = estado.update({})

    assert snapshot.mode == MODE_MANUAL
    assert snapshot.in_reset is True
    assert snapshot.updated_at == 123.0
    assert snapshot.alarms == []


def test_deriva_modo_pasos_y_continuo():
    estado, _reloj = crear()
    snapshot = estado.update({
        tags.MODE_MANUAL: 0,
        tags.PASO_ALAMBRE: 12,
        tags.PASO_PINZA: 0,
        tags.S4_CONTINUOUS: 1,
        tags.MODE_STEP: 1,
    })

    assert snapshot.mode == MODE_AUTOMATIC
    assert snapshot.is_manual is False
    assert snapshot.in_reset is False
    assert snapshot.step_wire == 12
    assert snapshot.continuous is True
    assert snapshot.step_mode is True
    assert snapshot.debug_enabled is False


def test_machine_state_como_respaldo_del_modo():
    estado, _reloj = crear()
    snapshot = estado.update({tags.MACHINE_STATE: 4})

    assert snapshot.mode == MODE_MANUAL


def test_sensores_y_salidas_desde_el_modelo():
    estado, _reloj = crear()
    snapshot = estado.update({
        "B1": True,
        "CMD_Y3": True,
        "Y3": True,
        "CMD_Y6": True,
        "Y6": False,
    })

    sensores = {item.tag: item for item in snapshot.sensors}
    salidas = {item.tag: item for item in snapshot.outputs}

    assert sensores["B1"].on is True
    assert sensores["B1"].label == "Sensor B1 (I3.3)"
    assert sensores["B2"].on is False
    assert salidas["CMD_Y3"].on is True
    assert salidas["CMD_Y3"].actual is True
    assert salidas["CMD_Y6"].on is True
    assert salidas["CMD_Y6"].actual is False


def test_alarmas_mantienen_hora_y_se_limpian():
    estado, reloj = crear()

    snapshot = estado.update({tags.SERVO_FAULT: True})
    assert [a.tag for a in snapshot.alarms] == [tags.SERVO_FAULT]
    assert snapshot.alarms[0].time == "08:00:00"
    primera = snapshot.alarms[0].since

    reloj.advance(5)
    snapshot = estado.update({tags.SERVO_FAULT: True})
    assert snapshot.alarms[0].since == primera  # no se refresca el timestamp

    snapshot = estado.update({})
    assert snapshot.alarms == []


def test_alarma_que_reaparece_estrena_hora():
    estado, reloj = crear()

    estado.update({tags.SERVO_FAULT: True})
    reloj.advance(30)
    estado.update({})
    reloj.advance(5)
    snapshot = estado.update({tags.SERVO_FAULT: True})

    assert snapshot.alarms[0].time == "08:00:35"


def test_conexion_se_refleja_en_el_estado():
    estado, _reloj = crear()
    estado.update({})

    snapshot = estado.set_connected(True)

    assert snapshot.connected is True
    estado.set_connected(False)
    assert estado.snapshot.connected is False


def test_to_dict_es_serializable():
    estado, _reloj = crear()
    estado.update({tags.PASO_ALAMBRE: 3, tags.SERVO_FAULT: True, "B1": True})

    datos = estado.snapshot.to_dict()

    json.dumps(datos)  # no debe lanzar
    assert datos["steps"] == {"wire": 3, "grip": 0, "sub3": 0, "sub": 0}
    assert datos["alarms"][0]["tag"] == tags.SERVO_FAULT
    assert any(s["tag"] == "B1" for s in datos["sensors"])
    assert "servo" in datos
