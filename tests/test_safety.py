"""Tests del soporte de reglas antichoque (configurables, vacias por defecto)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from hmi.core.events import EventBus
from hmi.core.lease import TakeResult
from hmi.core.service import CommandRejected, MachineService
from hmi.core.state import MachineState
from hmi.logic import tags
from hmi.logic.machine import (
    InterlockRule,
    MachineError,
    MachineModel,
)
from hmi.logic.safety import blocked_outputs, output_block_reason
from hmi.logic.view_models import OutputItem

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELO = MachineModel.from_json(
    PROJECT_ROOT / "config" / "machines" / "ma1.json")

REGLAS = {
    "CMD_Y8": InterlockRule(
        command="CMD_Y8",
        requires_on=("CMD_Y6",),
        requires_off=("CMD_Y9",),
    ),
}


def _items(**estado: tuple[bool, bool]) -> list[OutputItem]:
    """Crea OutputItem por tag: on/actual."""
    salida = []
    for tag, (on, actual) in estado.items():
        salida.append(OutputItem(
            tag=tag, label=MODELO.output_label(tag),
            on=on, actual=actual, actual_tag=tag))
    return salida


def test_por_defecto_no_hay_reglas_activas():
    assert MODELO.interlocks == {}


def test_parsea_reglas_y_valida_referencias():
    outputs = MODELO.outputs
    reglas = MachineModel._parse_interlocks(
        Path("ma1.json"),
        [{"command": "CMD_Y8", "requires_on": ["CMD_Y6"],
          "requires_off": ["CMD_Y9"]}],
        outputs)
    assert reglas["CMD_Y8"].requires_on == ("CMD_Y6",)
    assert reglas["CMD_Y8"].requires_off == ("CMD_Y9",)

    with pytest.raises(MachineError):
        MachineModel._parse_interlocks(
            Path("ma1.json"),
            [{"command": "CMD_NO_EXISTE"}], outputs)
    with pytest.raises(MachineError):
        MachineModel._parse_interlocks(
            Path("ma1.json"),
            [{"command": "CMD_Y8", "requires_on": ["CMD_Y8"]}], outputs)
    with pytest.raises(MachineError):
        MachineModel._parse_interlocks(
            Path("ma1.json"),
            [{"command": "CMD_Y8", "requires_on": ["CMD_Y6"],
              "requires_off": ["CMD_Y6"]}], outputs)


def test_bloquea_si_falta_requisito_on():
    modelo = replace(MODELO, interlocks=REGLAS)
    items = _items(CMD_Y6=(False, False), CMD_Y8=(False, False),
                   CMD_Y9=(False, False))
    motivo = output_block_reason(modelo, items, "CMD_Y8")
    assert motivo is not None
    assert "Primero activa V2" in motivo


def test_requisito_on_exige_confirmacion_real():
    modelo = replace(MODELO, interlocks=REGLAS)
    items = _items(CMD_Y6=(True, False), CMD_Y8=(False, False),
                   CMD_Y9=(False, False))
    assert output_block_reason(modelo, items, "CMD_Y8") is not None
    items = _items(CMD_Y6=(True, True), CMD_Y8=(False, False),
                   CMD_Y9=(False, False))
    assert output_block_reason(modelo, items, "CMD_Y8") is None


def test_bloquea_si_hay_conflicto_off():
    modelo = replace(MODELO, interlocks=REGLAS)
    items = _items(CMD_Y6=(True, True), CMD_Y8=(False, False),
                   CMD_Y9=(True, True))
    motivo = output_block_reason(modelo, items, "CMD_Y8")
    assert motivo is not None
    assert "Apaga antes V5" in motivo


def test_salidas_ya_activas_no_se_bloquean_para_apagar():
    modelo = replace(MODELO, interlocks=REGLAS)
    items = _items(CMD_Y6=(False, False), CMD_Y8=(True, True),
                   CMD_Y9=(False, False))
    assert blocked_outputs(modelo, items) == {}
    assert output_block_reason(modelo, items, "CMD_Y8") is not None
    # El servicio solo valida al activar; apagar siempre debe pasar.


class FakeRuntime:
    def __init__(self) -> None:
        self.writes: list[tuple[str, object]] = []
        self.listeners: list = []
        self.bus = EventBus()

    def subscribe(self, listener) -> None:
        self.listeners.append(listener)

    def write(self, tag: str, value: object) -> None:
        self.writes.append((tag, value))


def test_servicio_rechaza_forzado_incompatible():
    modelo = replace(MODELO, interlocks=REGLAS)
    runtime = FakeRuntime()
    estado = MachineState(modelo)
    servicio = MachineService(runtime, estado, modelo)
    servicio.bind()
    assert servicio.take_control("panel", local=True) == TakeResult.GRANTED
    estado.update({tags.MODE_MANUAL: 1})

    with pytest.raises(CommandRejected) as error:
        servicio.execute("panel", "force_output",
                         {"tag": "CMD_Y8", "state": True})
    assert error.value.code == "interlock"
    assert not any(tag == "CMD_Y8" for tag, _value in runtime.writes)

    # Tras confirmar V2 activa, ya permite V4.
    estado.update({tags.MODE_MANUAL: 1, "CMD_Y6": True, "Y6": True})
    servicio.execute("panel", "force_output",
                     {"tag": "CMD_Y8", "state": True})
    assert ("CMD_Y8", True) in runtime.writes

    # Apagar siempre se permite.
    servicio.execute("panel", "force_output",
                     {"tag": "CMD_Y8", "state": False})
    assert ("CMD_Y8", False) in runtime.writes
