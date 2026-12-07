"""Tests de la vista Test Servo: movimiento relativo y limites de MAXF."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hmi.logic.view_models import ServoTestStatus  # noqa: E402
from hmi.ui.views.servo_test_view import ServoTestView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = None


def _vista() -> ServoTestView:
    global _APP
    if QApplication.instance() is None:
        _APP = QApplication([])
    return ServoTestView()


def test_mover_relativo_suma_y_resta():
    vista = _vista()
    capturado: list[int] = []
    vista.move_requested.connect(capturado.append)
    vista._position = 1000
    vista._sp_pulses.setValue(3000)

    vista._dir_combo.setCurrentIndex(0)  # +
    vista._on_move()
    assert capturado[-1] == 4000

    vista._dir_combo.setCurrentIndex(1)  # -
    vista._on_move()
    assert capturado[-1] == -2000


def test_pulsos_no_bajan_de_cero():
    vista = _vista()
    vista._sp_pulses.setValue(500)

    vista._step_pulses(-1000)
    assert vista._sp_pulses.value() == 0

    vista._step_pulses(-1000)
    assert vista._sp_pulses.value() == 0


def test_maxf_solo_entre_5000_y_30000():
    vista = _vista()

    vista._sp_maxf.setValue(29000)
    vista._step_maxf(1000)
    assert vista._sp_maxf.value() == 30000
    vista._step_maxf(1000)
    assert vista._sp_maxf.value() == 30000

    vista._sp_maxf.setValue(5000)
    vista._step_maxf(-1000)
    assert vista._sp_maxf.value() == 5000

    vista._sp_maxf.setValue(40000)
    assert vista._sp_maxf.value() == 30000
    vista._sp_maxf.setValue(1000)
    assert vista._sp_maxf.value() == 5000


def test_aplicar_velocidad_emite_maxf():
    vista = _vista()
    capturado: list[int] = []
    vista.speed_apply_requested.connect(capturado.append)

    vista._sp_maxf.setValue(12000)
    vista._on_speed_apply()

    assert capturado == [12000]


def test_render_habilita_mover_solo_en_idle():
    vista = _vista()

    vista.render(ServoTestStatus(position=500, status=1))
    assert vista._btn_move.isEnabled() is True

    vista.render(ServoTestStatus(position=500, status=9, fault=True))
    assert vista._btn_move.isEnabled() is False

    vista.render(ServoTestStatus(position=500, status=4))
    assert vista._btn_move.isEnabled() is False


def test_avanzado_limita_minf_a_maxf():
    vista = _vista()
    capturado: list[tuple[int, int, int, int]] = []
    vista.advanced_params_requested.connect(
        lambda *args: capturado.append(args))

    vista._sp_maxf.setValue(10000)
    vista._sp_minf.setValue(20000)
    vista._sp_time.setValue(250)
    vista._sp_dirc.setValue(1)
    vista._sp_mode.setValue(0)

    vista._on_advanced_apply()

    assert capturado == [(10000, 250, 1, 0)]
    assert vista._sp_minf.value() == 10000
