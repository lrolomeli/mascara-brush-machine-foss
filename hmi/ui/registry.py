"""Registro de pestanas: metadatos, fabrica de vistas y capacidades."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtWidgets import QWidget

from hmi.logic.machine import MachineModel
from hmi.ui.views.diagnostics_view import DiagnosticsView
from hmi.ui.views.manual_view import ManualView
from hmi.ui.views.outputs_debug_view import OutputsDebugView
from hmi.ui.views.sensors_view import SensorsView
from hmi.ui.views.servo_test_view import ServoTestView
from hmi.ui.views.servo_view import ServoView
from hmi.ui.views.settings_view import SettingsView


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
    return OutputsDebugView(ctx.machine.output_items)


def _manual(ctx: ViewContext) -> QWidget:
    return ManualView()


def _servo(ctx: ViewContext) -> QWidget:
    return ServoView()


def _servo_test(ctx: ViewContext) -> QWidget:
    return ServoTestView()


def _diagnostics(ctx: ViewContext) -> QWidget:
    return DiagnosticsView(presets=ctx.machine.diagnostics_presets)


def _settings(ctx: ViewContext) -> QWidget:
    return SettingsView(ip=ctx.ip, port=ctx.port,
                        active_profile=ctx.profile_name)


TAB_SPECS: list[TabSpec] = [
    TabSpec("sensors", "Sensores", "Sensores", "sensors", _sensors),
    TabSpec("outputs", "Actuadores", "Salidas", "outputs", _outputs,
            ("manual_outputs",)),
    TabSpec("manual", "Depuracion por pasos", "Pasos", "manual", _manual,
            ("steps",)),
    TabSpec("servo", "Servo", "Servo", "servo", _servo, ("servo",)),
    TabSpec("servo_test", "Test Servo", "Test", "servo_test", _servo_test,
            ("servo",)),
    TabSpec("diagnostics", "Diagnostico", "Diag", "diagnostics", _diagnostics,
            ("diagnostics",)),
    TabSpec("settings", "Configuracion", "Config", "settings", _settings),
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
