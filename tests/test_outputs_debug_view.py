"""Tests de la vista de Actuadores: sin rebotes visuales ni escrituras extra."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.logic.machine import InterlockRule, MachineModel  # noqa: E402
from hmi.logic.view_models import OutputItem  # noqa: E402
from hmi.ui.views.outputs_debug_view import OutputsDebugView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None


def _vista(model=None) -> OutputsDebugView:
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    vista = OutputsDebugView(
        [("CMD_Y9", "V5")], model=model, confirm=lambda _tag, _label: True)
    vista.set_access(True, True)
    return vista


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
    assert widget._btn.text() == "APAGAR"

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
    assert widget._btn.text() == "ACTIVAR"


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


def test_cancelar_confirmacion_no_escribe():
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    vista = OutputsDebugView(
        [("CMD_Y9", "V5 · Bajar alambre")],
        confirm=lambda _tag, _label: False)
    vista.set_access(True, True)
    eventos: list[tuple[str, bool]] = []
    vista.output_command.connect(lambda tag, state: eventos.append((tag, state)))
    widget = vista._toggle_widgets["CMD_Y9"]

    widget._btn.click()

    assert eventos == []
    assert widget._btn.isChecked() is False
    assert widget._btn.text() == "ACTIVAR"


def test_regla_antichoque_deshabilita_y_bloquea():
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    modelo = MachineModel.from_json(
        Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")
    modelo = replace(modelo, interlocks={
        "CMD_Y8": InterlockRule(
            command="CMD_Y8", requires_on=("CMD_Y6",),
            requires_off=("CMD_Y9",)),
    })
    vista = OutputsDebugView(
        [("CMD_Y6", "V2"), ("CMD_Y8", "V4"), ("CMD_Y9", "V5")],
        model=modelo, confirm=lambda _tag, _label: True)
    vista.set_access(True, True)
    eventos: list[tuple[str, bool]] = []
    vista.output_command.connect(lambda tag, state: eventos.append((tag, state)))
    vista.render([
        OutputItem(tag="CMD_Y6", label="V2", on=False, actual=False,
                   actual_tag="Y6"),
        OutputItem(tag="CMD_Y8", label="V4", on=False, actual=False,
                   actual_tag="Y8"),
        OutputItem(tag="CMD_Y9", label="V5", on=False, actual=False,
                   actual_tag="Y9"),
    ])
    v4 = vista._toggle_widgets["CMD_Y8"]
    assert v4._btn.isEnabled() is False
    assert "Primero activa V2" in v4._block_label.text()
    v4._btn.click()
    assert eventos == []

    # V2 confirmada desbloquea V4.
    vista.render([
        OutputItem(tag="CMD_Y6", label="V2", on=True, actual=True,
                   actual_tag="Y6"),
        OutputItem(tag="CMD_Y8", label="V4", on=False, actual=False,
                   actual_tag="Y8"),
        OutputItem(tag="CMD_Y9", label="V5", on=False, actual=False,
                   actual_tag="Y9"),
    ])
    assert v4._btn.isEnabled() is True
    v4._btn.click()
    assert eventos == [("CMD_Y8", True)]


def test_entrada_y_salida_del_modo_manual():
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    vista = OutputsDebugView(
        [("CMD_Y9", "V5")], confirm=lambda _tag, _label: True)
    manual: list[bool] = []
    automatico: list[bool] = []
    vista.manual_requested.connect(lambda: manual.append(True))
    vista.automatic_requested.connect(lambda: automatico.append(True))

    # En automatico no se ven las valvulas, solo la tarjeta de entrada.
    assert vista._out_frame.isVisible() is False or vista._out_frame.isHidden()
    assert vista._entry_frame.isHidden() is False
    assert "RESET" in vista._entry_warning.text()
    vista._btn_enter.click()
    assert manual == [True]

    # Pidiendo modo manual no se habilitan las valvulas aun.
    vista.set_access(False, True, pending=True)
    assert vista._out_frame.isHidden() is True
    assert vista._btn_enter.isEnabled() is False
    assert "ACTIVANDO" in vista._btn_enter.text()

    # PLC confirma y hay PIN: se muestran valvulas y boton para volver.
    vista.set_access(True, True, pending=False)
    assert vista._out_frame.isHidden() is False
    assert vista._active_frame.isHidden() is False
    assert vista._puede_forzar() is True
    vista._btn_leave.click()
    assert automatico == [True]

    # Manual activo desde otro cliente pero sin PIN local: bloqueado.
    vista.set_access(True, False)
    assert vista._out_frame.isHidden() is True
    assert vista._btn_enter.isEnabled() is True
    assert "DESBLOQUEAR" in vista._btn_enter.text()
