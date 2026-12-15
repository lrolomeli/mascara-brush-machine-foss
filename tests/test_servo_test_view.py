"""Tests de la vista Servo: movimiento relativo y limites de MAXF."""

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


def test_botones_ajuste_fino_suman_y_restan():
    from PySide6.QtWidgets import QPushButton

    vista = _vista()
    botones = {b.text(): b for b in vista.findChildren(QPushButton)}
    assert {"-100", "-10", "-1", "+1", "+10", "+100"} <= botones.keys()

    vista._sp_pulses.setValue(1000)
    botones["+1"].click()
    assert vista._sp_pulses.value() == 1001
    botones["+10"].click()
    assert vista._sp_pulses.value() == 1011
    botones["+100"].click()
    assert vista._sp_pulses.value() == 1111
    botones["-1"].click()
    assert vista._sp_pulses.value() == 1110
    botones["-10"].click()
    assert vista._sp_pulses.value() == 1100
    botones["-100"].click()
    assert vista._sp_pulses.value() == 1000


def test_ajuste_fino_respeta_limites():
    vista = _vista()

    vista._sp_pulses.setValue(50)
    vista._step_pulses(-100)
    assert vista._sp_pulses.value() == 0

    vista._sp_pulses.setValue(10_000_000)
    vista._step_pulses(100)
    assert vista._sp_pulses.value() == 10_000_000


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


def test_direccion_clockwise_y_counter():
    vista = _vista()
    etiquetas = [vista._dir_combo.itemText(i)
                 for i in range(vista._dir_combo.count())]
    assert etiquetas == ["Horario (CW)", "Antihorario (CCW)"]
    assert vista._dir_combo.itemData(0) == 1
    assert vista._dir_combo.itemData(1) == -1


def test_maxf_arranca_en_30000():
    vista = _vista()
    assert vista._sp_maxf.value() == 30000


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


def test_checkbox_sin_servo_emite_y_bloquea_controles():
    vista = _vista()
    capturado: list[bool] = []
    vista.disabled_changed.connect(capturado.append)

    vista._chk_disabled.setChecked(True)

    assert capturado == [True]
    assert vista._chk_disabled.isChecked() is True
    assert vista._btn_enable.isEnabled() is False
    assert vista._btn_move.isEnabled() is False

    vista.render(ServoTestStatus(disabled=True))
    assert "SIN USO" in vista._status_label.text()
    assert vista._chk_disabled.isEnabled() is True


def test_render_sincroniza_checkbox_sin_servo():
    vista = _vista()
    vista.render(ServoTestStatus(disabled=True))
    assert vista._chk_disabled.isChecked() is True
