"""Registro de pestanas: metadatos, fabrica de vistas y capacidades."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtWidgets import QWidget

from hmi.logic.machine import MachineModel
from hmi.ui.views.debug_view import DebugView
from hmi.ui.views.diagnostics_view import DiagnosticsView
from hmi.ui.views.outputs_debug_view import OutputsDebugView
from hmi.ui.views.sensors_view import SensorsView
from hmi.ui.views.servo_test_view import ServoTestView
from hmi.ui.views.settings_view import SettingsView
from hmi.ui.views.work_view import WorkView


@dataclass(frozen=True)
class ViewContext:
    """Dependencias compartidas que necesitan las vistas al construirse."""

    machine: MachineModel
    ip: str
    port: int
    profile_name: str


@dataclass(frozen=True)
class TabSpec:
    key: str
    title: str
    nav_label: str
    icon: str
    factory: Callable[[ViewContext], QWidget]
    capabilities: tuple[str, ...] = ()


def _sensors(ctx: ViewContext) -> QWidget:
    return SensorsView(ctx.machine.sensor_items)


def _outputs(ctx: ViewContext) -> QWidget:
    return OutputsDebugView(ctx.machine.output_items, model=ctx.machine)


def _work(ctx: ViewContext) -> QWidget:
    return WorkView(ctx.machine.subroutines)


def _debug(ctx: ViewContext) -> QWidget:
    return DebugView(ctx.machine.mini_routines, ctx.machine.subroutines)


def _servo(ctx: ViewContext) -> QWidget:
    return ServoTestView()


def _diagnostics(ctx: ViewContext) -> QWidget:
    return DiagnosticsView(presets=ctx.machine.diagnostics_presets)


def _settings(ctx: ViewContext) -> QWidget:
    return SettingsView(ip=ctx.ip, port=ctx.port,
                        active_profile=ctx.profile_name)


TAB_SPECS: list[TabSpec] = [
    TabSpec("work", "Trabajo", "Trabajo", "work", _work, ("steps",)),
    TabSpec("debug", "Depuración", "Depur.", "debug", _debug, ("steps",)),
    TabSpec("outputs", "Válvulas", "Válvulas", "outputs", _outputs,
            ("manual_outputs",)),
    TabSpec("sensors", "Sensores", "Sensores", "sensors", _sensors),
    TabSpec("servo", "Servo", "Servo", "servo", _servo, ("servo",)),
    TabSpec("diagnostics", "Diagnóstico", "Diag", "diagnostics", _diagnostics,
            ("diagnostics",)),
    TabSpec("settings", "Configuración", "Config", "settings", _settings),
]


def tabs_for_machine(machine: MachineModel) -> list[TabSpec]:
    """Pestanas habilitadas por la maquina y sus capacidades."""
    selected = set(machine.tabs)
    result = []
    for spec in TAB_SPECS:
        if spec.key not in selected:
            continue
        if not set(spec.capabilities).issubset(machine.capabilities):
            continue
        result.append(spec)
    return result


def build_views(machine: MachineModel,
                context: ViewContext) -> dict[str, QWidget]:
    """Construye solo las vistas de las pestanas habilitadas."""
    return {spec.key: spec.factory(context) for spec in tabs_for_machine(machine)}
