"""Smoke tests de arranque (sin PLC y sin pantalla fisica)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from hmi.comms.modbus_worker import ModbusWorker  # noqa: E402
from hmi.comms.plc_adapter import ModbusTCPAdapter, PLCProfile  # noqa: E402
from hmi.logic.machine import MachineModel  # noqa: E402
from hmi.ui.alarm_bar import AlarmBar  # noqa: E402
from hmi.ui.main_window import MainWindow  # noqa: E402
from hmi.ui.theme import apply_theme  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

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
        assert window._stacked.currentWidget() is window._manual_view
    finally:
        window.close()
        worker.stop()


def test_manual_exige_pin_de_operario(qapp, monkeypatch):
    profile = PLCProfile.from_json(PROFILES_DIR / "generic_kinco.json")
    machine = MachineModel.from_json(MACHINE_PATH)
    worker = ModbusWorker(ModbusTCPAdapter(profile))
    window = MainWindow(worker, ip="127.0.0.1", port=5020,
                        profile_name="generic_kinco", machine=machine)
    try:
        qapp.processEvents()
        assert window._is_manual is False
        assert window._outputs_debug_view._puede_forzar() is False

        # Si se cancela/falla el PIN, no se cambia a MANUAL.
        monkeypatch.setattr(window, "_authorize_manual", lambda: False)
        window._on_mode_requested("MANUAL")
        assert window._mode_ctrl.current_mode == "AUTOMATIC"
        assert window._manual_authorized is False
        assert window._outputs_debug_view._puede_forzar() is False

        # Con PIN correcto si entra y desbloquea válvulas.
        monkeypatch.setattr(window, "_authorize_manual", lambda: True)
        window._on_mode_requested("MANUAL")
        assert window._mode_ctrl.current_mode == "MANUAL"
        assert window._manual_authorized is True
        assert window._outputs_debug_view._puede_forzar() is True

        # Al volver a AUTOMATICO se revoca la autorización.
        window._on_mode_requested("AUTOMATIC")
        assert window._manual_authorized is False
        assert window._outputs_debug_view._puede_forzar() is False
    finally:
        window.close()
        worker.stop()
