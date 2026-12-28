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
    assert keys == ["work", "debug", "outputs", "sensors", "servo",
                    "diagnostics", "settings"]

    sin_servo = replace(MACHINE, capabilities=["steps", "manual_outputs",
                                               "diagnostics"])
    keys = [tab.key for tab in tabs_for_machine(sin_servo)]
    assert "servo" not in keys


def test_catalogo_de_pasos():
    assert [sub.id for sub in MACHINE.subroutines] == [1, 2, 3]
    assert MACHINE.is_valid_target(1, 100) is True
    assert MACHINE.is_valid_target(1, 200) is False
    assert MACHINE.previous_target(2, 200) == (1, 150)
    assert MACHINE.previous_target(1, 100) is None
    assert MACHINE.next_target(3, 330) == (3, 390)
    assert MACHINE.subroutine(3).release_step == 330
    assert MACHINE.subroutine(1).pending is False
    assert MACHINE.subroutine(2).pending is True
    assert MACHINE.subroutine(3).pending is True
    assert [mr.id for mr in MACHINE.mini_routines] == [
        "MR1", "MR2", "MR3", "MR4"]
    assert MACHINE.mini_routines[0].entry == 100
    assert MACHINE.mini_routines[0].steps == (100, 110, 120)
    assert MACHINE.mini_routine_for_step(1, 120).id == "MR1"
    assert [mr.entry for mr in MACHINE.mini_routines_for(1)] == [
        100, 130, 140, 150]


def test_detecta_registro_de_subrutina_inexistente():
    sub1 = replace(MACHINE.subroutine(1), register="NO_EXISTE")
    broken = replace(MACHINE, subroutines=[sub1])
    problems = broken.validate(PROFILE)
    assert any("NO_EXISTE" in problem for problem in problems)
