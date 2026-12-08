"""Tests de la vista de depuracion por pasos."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.logic.machine import MachineModel  # noqa: E402
from hmi.logic.view_models import StepsState  # noqa: E402
from hmi.ui.views.manual_view import ManualView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None
MODELO = MachineModel.from_json(
    Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")


def _vista() -> ManualView:
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    return ManualView(MODELO.subroutines)


def test_paso_atras_cruza_de_subrutina():
    vista = _vista()
    vista.render(StepsState(wire=0, grip=200, sub_id=2))
    capturado: list[tuple[int, int]] = []
    vista.step_jump.connect(lambda sub, paso: capturado.append((sub, paso)))

    vista._on_prev()

    assert capturado == [(1, 190)]


def test_ir_a_paso_emite_el_destino_elegido():
    vista = _vista()
    capturado: list[tuple[int, int]] = []
    vista.step_jump.connect(lambda sub, paso: capturado.append((sub, paso)))

    vista._on_jump()

    assert capturado == [(1, 100)]


def test_controles_se_deshabilitan_sin_paso_a_paso():
    vista = _vista()

    vista.set_enabled(False)

    assert vista._btn_prev.isEnabled() is False
    assert vista._btn_next.isEnabled() is False
    assert vista._btn_reset.isEnabled() is False
    assert vista._btn_jump.isEnabled() is False
