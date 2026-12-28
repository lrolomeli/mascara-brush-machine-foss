"""Tests del Tablero Principal y depuracion por pasos."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.logic.machine import MachineModel  # noqa: E402
from hmi.logic.view_models import MachineMode, StepsState  # noqa: E402
from hmi.ui.views.dashboard_view import DashboardView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None
MODELO = MachineModel.from_json(
    Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")


def _vista() -> DashboardView:
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    return DashboardView(MODELO.subroutines)


def test_paso_atras_va_al_anterior():
    vista = _vista()
    vista.render(StepsState(wire=130, sub_id=1))
    capturado: list[tuple[int, int]] = []
    vista.step_jump.connect(lambda sub, paso: capturado.append((sub, paso)))

    vista._on_prev()

    assert capturado == [(1, 120)]


def test_ir_a_paso_emite_el_destino_elegido():
    vista = _vista()
    capturado: list[tuple[int, int]] = []
    vista.step_jump.connect(lambda sub, paso: capturado.append((sub, paso)))

    vista._on_jump()

    assert capturado == [(1, 100)]
    assert vista._sub_combo.count() == 1  # Sub2/Sub3 pendientes no aparecen


def test_sub2_y_sub3_no_ensucian_la_vista():
    vista = _vista()
    vista.render(StepsState(wire=130, grip=0))
    assert set(vista._displays) == {1}
    assert vista._displays[1]._value_label.text() == "130"


def test_estado_marcha_muestra_paso_y_siguiente():
    vista = _vista()
    vista.apply_mode(MachineMode(is_manual=False, in_reset=False))
    vista.render(StepsState(wire=120))
    assert "120" in vista._step_label.text()
    assert "V4 ON" in vista._step_label.text()
    assert "130" in vista._next_label.text()
    assert "EN MARCHA" in vista._state_label.text()


def test_controles_de_paso_solo_en_depuracion():
    vista = _vista()
    vista.apply_mode(MachineMode(is_manual=False, in_reset=True,
                                 step_mode=False))
    assert vista._debug_controls.isHidden() is True
    assert vista._btn_next.isEnabled() is False

    capturado: list[bool] = []
    vista.debug_mode_changed.connect(capturado.append)
    vista._chk_debug.setChecked(True)
    assert capturado == [True]
    assert vista._debug_controls.isHidden() is False
    assert vista._btn_next.isEnabled() is True

    vista._chk_debug.setChecked(False)
    assert capturado == [True, False]
    assert vista._debug_controls.isHidden() is True
    assert vista._btn_next.isEnabled() is False


def test_switch_debug_deshabilitado_sin_reset_o_en_manual():
    vista = _vista()
    vista.apply_mode(MachineMode(is_manual=True, in_reset=True))
    assert vista._chk_debug.isEnabled() is False

    vista.apply_mode(MachineMode(is_manual=False, in_reset=False))
    assert vista._chk_debug.isEnabled() is False

    vista.apply_mode(MachineMode(is_manual=False, in_reset=True))
    assert vista._chk_debug.isEnabled() is True


def test_accesos_rapidos_navegan_y_muestran_resumen():
    vista = _vista()
    destinos: list[str] = []
    vista.view_requested.connect(destinos.append)
    assert set(vista._quick_buttons) == {
        "sensors", "outputs", "servo", "diagnostics", "settings"}

    vista._quick_buttons["outputs"].click()
    assert destinos == ["outputs"]

    vista.set_quick_summary("sensors", "2 de 6 activos")
    assert "2 de 6 activos" in vista._quick_buttons["sensors"].text()

    vista.set_default_pin_warning(True)
    assert vista._pin_warning.isVisible() is False  # sin mostrar aun
    vista.show()
    vista.set_default_pin_warning(True)
    assert vista._pin_warning.isVisible() is True
