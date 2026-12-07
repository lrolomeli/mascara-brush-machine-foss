"""La pestana de diagnostico debe marcar en la peticion lo que se registra."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.ui.views.diagnostics_view import DiagnosticsView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None


def _vista() -> DiagnosticsView:
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    return DiagnosticsView()


def test_payload_incluye_registro_y_nota():
    vista = _vista()
    vista._record_check.setChecked(True)
    vista._note_edit.setText("fallo pinza")
    capturado: list = []
    vista.read_requested.connect(capturado.append)

    vista._request_read()

    assert capturado, "no se emitio read_requested"
    primero = capturado[0][0]
    assert primero["record"] is True
    assert primero["note"] == "fallo pinza"
    assert primero["source"] == "qt"
    assert primero["area"] == "holding"


def test_guardar_ahora_fuerza_registro():
    vista = _vista()
    vista._record_check.setChecked(False)
    capturado: list = []
    vista.read_requested.connect(capturado.append)

    vista._save_now()

    assert capturado
    assert capturado[0][0]["record"] is True
