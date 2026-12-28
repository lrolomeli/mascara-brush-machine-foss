"""Smoke tests de arranque (sin PLC y sin pantalla fisica)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from hmi.comms.modbus_worker import ModbusWorker  # noqa: E402
from hmi.comms.plc_adapter import ModbusTCPAdapter, PLCProfile  # noqa: E402
from hmi.logic.machine import MachineModel  # noqa: E402
from hmi.logic.view_models import MachineMode  # noqa: E402
from hmi.ui.alarm_bar import AlarmBar  # noqa: E402
from hmi.ui.main_window import MainWindow  # noqa: E402
from hmi.ui.theme import apply_theme  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROFILES_DIR = PROJECT_ROOT / "config" / "plc_profiles"
MACHINE_PATH = PROJECT_ROOT / "config" / "machines" / "ma1.json"


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    yield app


def test_todos_los_perfiles_cargan():
    profiles = sorted(PROFILES_DIR.glob("*.json"))
    assert profiles, "no hay perfiles PLC"
    for path in profiles:
        profile = PLCProfile.from_json(path)
        assert profile.tags, f"{path.name} no tiene tags"


def test_maquina_y_perfil_son_consistentes():
    profile = PLCProfile.from_json(PROFILES_DIR / "generic_kinco.json")
    machine = MachineModel.from_json(MACHINE_PATH)
    assert machine.plc_profile == "generic_kinco"
    assert machine.validate(profile) == []
    assert machine.sensor_items and machine.output_items and machine.alarm_items


def test_alarma_reaparece_tras_limpiar(qapp):
    bar = AlarmBar()
    alarms = [{"name": "H3", "timestamp": "T0"}]
    bar.update_alarms(alarms)
    assert not bar.isHidden()
    bar._on_clear_alarms()
    assert bar.isHidden()
    bar.update_alarms(alarms)
    assert not bar.isHidden()


def test_ventana_principal_arranca(qapp):
    profile = PLCProfile.from_json(PROFILES_DIR / "generic_kinco.json")
    machine = MachineModel.from_json(MACHINE_PATH)
    worker = ModbusWorker(ModbusTCPAdapter(profile))
    window = MainWindow(worker, ip="127.0.0.1", port=5020,
                        profile_name="generic_kinco", machine=machine)
    try:
        qapp.processEvents()
        assert window._stacked.count() == len(window._views)
        assert window._stacked.count() > 0
        assert window._stacked.currentWidget() is window._work_view
        assert not hasattr(window._controls, "_mode_toggle")
        assert not hasattr(window, "_dashboard_view")
    finally:
        window.close()
        worker.stop()


def test_manual_desde_valvulas_con_pin_y_salida_a_observacion(
        qapp, monkeypatch):
    profile = PLCProfile.from_json(PROFILES_DIR / "generic_kinco.json")
    machine = MachineModel.from_json(MACHINE_PATH)
    worker = ModbusWorker(ModbusTCPAdapter(profile))
    window = MainWindow(worker, ip="127.0.0.1", port=5020,
                        profile_name="generic_kinco", machine=machine)
    try:
        qapp.processEvents()
        window._connected = True
        assert window._current_view == "work"
        assert window._outputs_debug_view._puede_forzar() is False

        # Cancelar la confirmacion no cambia de vista.
        monkeypatch.setattr(window, "_confirm_manual_reset", lambda: False)
        monkeypatch.setattr(window, "_authorize_manual", lambda: True)
        window._on_view_selected("outputs")
        assert window._current_view == "work"

        # Confirmar pero fallar el PIN tampoco.
        monkeypatch.setattr(window, "_confirm_manual_reset", lambda: True)
        monkeypatch.setattr(window, "_authorize_manual", lambda: False)
        window._on_view_selected("outputs")
        assert window._current_view == "work"

        # Confirmar + PIN: pasa a Valvulas, RESET y peticion de manual.
        monkeypatch.setattr(window, "_authorize_manual", lambda: True)
        escrituras: list[tuple[str, object]] = []
        window._commands._write = lambda tag, value: escrituras.append((tag, value))
        window._on_view_selected("outputs")
        assert window._current_view == "outputs"
        assert ("CMD_PAUSE", True) in escrituras
        assert window._context_pending == "outputs"
        assert window._outputs_debug_view._puede_forzar() is False

        # El PLC confirma modo manual efectivo: se habilitan valvulas.
        window._mode_ctrl._hold_until = 0.0
        window._on_machine_mode(MachineMode(is_manual=True, in_reset=True))
        assert window._context_pending is None
        assert window._outputs_debug_view._puede_forzar() is True

        # Salir a una vista de observacion no exige reset; apaga y sale manual.
        escrituras.clear()
        window._on_view_selected("sensors")
        assert window._current_view == "sensors"
        assert window._context_view == "work"
        assert window._is_manual is False or not window._manual_authorized
        assert window._outputs_debug_view._puede_forzar() is False
        assert any(tag.startswith("CMD_Y") and value is False
                   for tag, value in escrituras)
    finally:
        window.close()
        worker.stop()


def test_guardas_de_reset_y_cambio_a_debug(qapp, monkeypatch):
    profile = PLCProfile.from_json(PROFILES_DIR / "generic_kinco.json")
    machine = MachineModel.from_json(MACHINE_PATH)
    worker = ModbusWorker(ModbusTCPAdapter(profile))
    window = MainWindow(worker, ip="127.0.0.1", port=5020,
                        profile_name="generic_kinco", machine=machine)
    try:
        qapp.processEvents()
        window._connected = True
        mensajes: list[tuple] = []
        monkeypatch.setattr(
            QMessageBox, "information",
            lambda *args, **kwargs: mensajes.append(args))
        monkeypatch.setattr(
            QMessageBox, "warning",
            lambda *args, **kwargs: mensajes.append(args))

        # Sin reset no se entra en Depuracion, Valvulas ni Servo.
        window._mode = MachineMode(is_manual=False, in_reset=False)
        for key in ("debug", "outputs", "servo"):
            window._on_view_selected(key)
            assert window._current_view == "work"
        assert len(mensajes) == 3

        # Vistas de observacion si se pueden abrir sin reset.
        window._on_view_selected("sensors")
        assert window._current_view == "sensors"
        window._on_view_selected("work")
        assert window._current_view == "work"

        # En reset, entrar en Depuracion activa step mode por debajo.
        window._mode = MachineMode(is_manual=False, in_reset=True)
        escrituras: list[tuple[str, object]] = []
        window._commands._write = lambda tag, value: escrituras.append((tag, value))
        window._on_view_selected("debug")
        assert window._current_view == "debug"
        assert window._context_pending == "debug"
        assert ("MODE_STEP", True) in escrituras
        assert ("S4_CONTINUOUS", False) in escrituras
        assert window._debug_view._btn_next.isEnabled() is False

        window._mode_ctrl._hold_until = 0.0
        window._on_machine_mode(MachineMode(
            is_manual=False, in_reset=True, step_mode=True))
        assert window._context_pending is None
        assert window._debug_view._btn_next.isEnabled() is True

        # Volver a Trabajo en reset desactiva step mode.
        window._on_view_selected("work")
        assert window._current_view == "work"
        assert ("MODE_STEP", False) in escrituras
    finally:
        window.close()
        worker.stop()


def test_botones_de_ciclo_escriben_continuo_y_arranque():
    profile = PLCProfile.from_json(PROFILES_DIR / "generic_kinco.json")
    machine = MachineModel.from_json(MACHINE_PATH)
    worker = ModbusWorker(ModbusTCPAdapter(profile))
    window = MainWindow(worker, ip="127.0.0.1", port=5020,
                        profile_name="generic_kinco", machine=machine)
    try:
        window._connected = True
        escrituras: list[tuple[str, object]] = []
        window._commands._write = lambda tag, value: escrituras.append((tag, value))
        window._on_work_continuous()
        assert escrituras == [("S4_CONTINUOUS", True), ("CMD_START", True)]
        escrituras.clear()
        window._on_work_single()
        assert escrituras == [("S4_CONTINUOUS", False), ("CMD_START", True)]
        escrituras.clear()
        window._on_stop()
        assert escrituras == [("S4_CONTINUOUS", False),
                              ("CMD_CYCLE_STOP", True)]
        escrituras.clear()
        window._on_reset()
        assert escrituras == [("S4_CONTINUOUS", False),
                              ("CMD_PAUSE", True)]
    finally:
        window.close()
        worker.stop()


def test_sin_plc_navegacion_libre_solo_consulta(qapp, monkeypatch):
    profile = PLCProfile.from_json(PROFILES_DIR / "generic_kinco.json")
    machine = MachineModel.from_json(MACHINE_PATH)
    worker = ModbusWorker(ModbusTCPAdapter(profile))
    window = MainWindow(worker, ip="127.0.0.1", port=5020,
                        profile_name="generic_kinco", machine=machine)
    try:
        qapp.processEvents()
        assert window._connected is False
        mensajes: list[tuple] = []
        monkeypatch.setattr(
            QMessageBox, "information",
            lambda *args, **kwargs: mensajes.append(args))
        monkeypatch.setattr(
            QMessageBox, "warning",
            lambda *args, **kwargs: mensajes.append(args))
        escrituras: list[tuple[str, object]] = []
        window._commands._write = lambda tag, value: escrituras.append((tag, value))

        # Se pueden visitar todas las vistas sin RESET ni PIN ni bloqueos.
        for key in ("debug", "outputs", "servo", "sensors",
                    "diagnostics", "settings", "work"):
            window._on_view_selected(key)
            assert window._current_view == key
        assert mensajes == []

        # Controles de maquina deshabilitados sin conexion.
        assert window._controls._btn_stop.isEnabled() is False
        assert window._controls._btn_reset.isEnabled() is False
        assert window._work_view._btn_continuous.isEnabled() is False
        assert window._work_view._btn_single.isEnabled() is False
        assert window._debug_view._btn_next.isEnabled() is False
        assert window._outputs_debug_view._puede_forzar() is False
        assert window._servo_view._btn_enable.isEnabled() is False
        assert window._settings_view._btn_save.isEnabled() is True

        # Ningun manejador escribe al PLC desconectado.
        window._on_stop()
        window._on_reset()
        window._on_work_continuous()
        window._on_work_single()
        assert escrituras == []

        # Ver Valvulas sin conexion y luego reconectar: vuelve a Trabajo.
        window._on_view_selected("outputs")
        window._on_connection(True)
        assert window._current_view == "work"
        assert window._controls._btn_stop.isEnabled() is True
        assert window._work_view._btn_continuous.isEnabled() is True
    finally:
        window.close()
        worker.stop()
