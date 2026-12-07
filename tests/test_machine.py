"""Tests del modelo de maquina y del registro de pestanas."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from hmi.comms.plc_adapter import PLCProfile
from hmi.logic.machine import MachineModel, SensorDef
from hmi.ui.registry import tabs_for_machine

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROFILE = PLCProfile.from_json(
    PROJECT_ROOT / "config" / "plc_profiles" / "generic_kinco.json")
MACHINE = MachineModel.from_json(
    PROJECT_ROOT / "config" / "machines" / "ma1.json")


def test_maquina_valida_contra_perfil():
    assert MACHINE.validate(PROFILE) == []
    assert "VW122" in MACHINE.diagnostics_presets["Alarmas"]


def test_detecta_tag_inexistente():
    broken = replace(MACHINE, sensors=[SensorDef("NO_EXISTE", "x")])
    problems = broken.validate(PROFILE)
    assert any("NO_EXISTE" in problem for problem in problems)


def test_detecta_tipo_incorrecto():
    broken = replace(MACHINE, sensors=[SensorDef("CMD_START", "x")])
    problems = broken.validate(PROFILE)
    assert any("discrete_input" in problem for problem in problems)


def test_registro_filtra_por_capacidades():
    keys = [tab.key for tab in tabs_for_machine(MACHINE)]
    assert keys == ["sensors", "outputs", "manual", "servo", "servo_test",
                    "diagnostics", "settings"]

    sin_servo = replace(MACHINE, capabilities=["steps", "manual_outputs",
                                               "diagnostics"])
    keys = [tab.key for tab in tabs_for_machine(sin_servo)]
    assert "servo" not in keys
    assert "servo_test" not in keys
