"""Tests de la vista de Actuadores: sin rebotes visuales ni escrituras extra."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.logic.view_models import OutputItem  # noqa: E402
from hmi.ui.views.outputs_debug_view import OutputsDebugView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None


def _vista() -> OutputsDebugView:
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    return OutputsDebugView([("CMD_Y9", "V5")])


def _item(on: bool, actual: bool = False) -> OutputItem:
    return OutputItem(tag="CMD_Y9", label="V5", on=on, actual=actual)


def test_render_con_valor_viejo_no_rebota_ni_escribe():
    vista = _vista()
    eventos: list[tuple[str, bool]] = []
    vista.output_command.connect(lambda tag, state: eventos.append((tag, state)))
    widget = vista._toggle_widgets["CMD_Y9"]

    widget._btn.click()
    assert eventos == [("CMD_Y9", True)]

    # Llega un render con el eco viejo OFF antes de que el PLC confirme.
    vista.render([_item(on=False)])
    assert eventos == [("CMD_Y9", True)]
    assert widget._btn.isChecked() is True
    assert widget._btn.text() == "ON"

    # El PLC confirma ON: se limpia el pendiente y no se escribe de nuevo.
    vista.render([_item(on=True, actual=True)])
    assert eventos == [("CMD_Y9", True)]
    assert widget._btn.isChecked() is True


def test_pendiente_caduca_y_sincroniza_con_el_plc():
    vista = _vista()
    eventos: list[tuple[str, bool]] = []
    vista.output_command.connect(lambda tag, state: eventos.append((tag, state)))
    widget = vista._toggle_widgets["CMD_Y9"]

    widget._btn.click()
    vista._pending["CMD_Y9"] = (True, 0.0)
    vista.render([_item(on=False)])
    assert eventos == [("CMD_Y9", True)]
    assert widget._btn.isChecked() is False
    assert widget._btn.text() == "OFF"


def test_apagar_salidas_deja_pendiente_en_off():
    vista = _vista()
    eventos: list[tuple[str, bool]] = []
    vista.output_command.connect(lambda tag, state: eventos.append((tag, state)))
    limpiar: list[bool] = []
    vista.clear_outputs_requested.connect(lambda: limpiar.append(True))
    widget = vista._toggle_widgets["CMD_Y9"]
    widget._btn.click()

    vista._btn_clear.click()
    assert limpiar == [True]
    assert widget._btn.isChecked() is False

    # Aunque llegue un eco viejo ON, no se vuelve a encender.
    vista.render([_item(on=True)])
    assert widget._btn.isChecked() is False
    assert eventos == [("CMD_Y9", True)]
