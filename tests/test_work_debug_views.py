"""Tests de las vistas Trabajo y Depuracion."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.logic.machine import MachineModel  # noqa: E402
from hmi.logic.view_models import MachineMode, StepsState  # noqa: E402
from hmi.ui.views.debug_view import DebugView  # noqa: E402
from hmi.ui.views.work_view import WorkView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None
MODELO = MachineModel.from_json(
    Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")


def _app():
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])


def _work() -> WorkView:
    _app()
    return WorkView(MODELO.subroutines)


def _debug() -> DebugView:
    _app()
    return DebugView(MODELO.mini_routines, MODELO.subroutines)


def test_trabajo_listo_y_botones_de_ciclo():
    vista = _work()
    escrituras: list[str] = []
    vista.continuous_requested.connect(lambda: escrituras.append("continuo"))
    vista.single_requested.connect(lambda: escrituras.append("unico"))

    vista.apply_mode(MachineMode(is_manual=False, in_reset=True))
    vista.render(StepsState(wire=0))
    assert "LISTO" in vista._state_label.text()
    assert vista._btn_continuous.isEnabled() is True
    assert vista._btn_single.isEnabled() is True

    vista._btn_continuous.click()
    vista._btn_single.click()
    assert escrituras == ["continuo", "unico"]

    # En marcha no se puede lanzar otro ciclo.
    vista.render(StepsState(wire=110))
    assert "TRABAJANDO" in vista._state_label.text()
    assert vista._btn_continuous.isEnabled() is False
    assert vista._btn_single.isEnabled() is False

    # Al terminar (100) se puede lanzar otro.
    vista.render(StepsState(wire=100))
    assert "CICLO TERMINADO" in vista._state_label.text()
    assert vista._btn_single.isEnabled() is True


def test_debug_lista_minirrutinas_y_navega():
    vista = _debug()
    _app()
    destinos: list[tuple[int, int]] = []
    siguiente: list[bool] = []
    vista.step_jump.connect(lambda sub, step: destinos.append((sub, step)))
    vista.step_next.connect(lambda: siguiente.append(True))

    misecuencia = MachineMode(is_manual=False, in_reset=True,
                              step_mode=True)
    vista.apply_mode(misecuencia)
    assert vista._combo.count() == 4
    assert vista._combo.itemText(0) == "MR1 · Doblado del alambre"

    # En 100 (inicio de MR1) se puede avanzar, no retroceder.
    vista.render(StepsState(wire=100))
    assert vista._btn_next.isEnabled() is True
    assert vista._btn_prev.isEnabled() is False
    vista._btn_next.click()
    assert siguiente == [True]

    # En 110/120 la mini-rutina se esta ejecutando: no se salta.
    vista.render(StepsState(wire=120))
    assert vista._btn_next.isEnabled() is False
    assert vista._btn_jump.isEnabled() is False
    assert "Ejecutando" in vista._hint_label.text()

    # En 130 ya termino MR1: retroceder va a la entrada de MR1 (100).
    vista.render(StepsState(wire=130))
    assert vista._btn_prev.isEnabled() is True
    assert vista._btn_next.isEnabled() is True
    vista._on_prev()
    assert destinos[-1] == (1, 100)

    # IR AL PASO salta a la mini-rutina elegida.
    idx = vista._combo.findData("1:150")
    vista._combo.setCurrentIndex(idx)
    vista._on_jump()
    assert destinos[-1] == (1, 150)


def test_debug_deshabilitado_sin_step_mode():
    vista = _debug()
    vista.apply_mode(MachineMode(is_manual=False, in_reset=True,
                                 step_mode=False))
    vista.render(StepsState(wire=100))
    assert vista._btn_next.isEnabled() is False
    assert vista._btn_jump.isEnabled() is False
    assert "Preparando" in vista._hint_label.text()
