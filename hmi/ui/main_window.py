"""Ventana principal del HMI industrial."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Slot
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hmi.app_config import CONFIG_DIR, load_app_config, save_app_config
from hmi.comms.modbus_worker import ModbusWorker
from hmi.comms.plc_adapter import PLCProfile, ProfileError
from hmi.logic import presenters
from hmi.logic.alarms import AlarmController
from hmi.logic.commands import CommandRouter
from hmi.logic.machine import MachineModel
from hmi.logic.machine_mode import MachineModeController
from hmi.logic.servo_sweep import ServoSweepController
from hmi.ui.alarm_bar import AlarmBar
from hmi.ui.controls_panel import ControlsPanel
from hmi.ui.navigation import NavigationSidebar
from hmi.ui.registry import ViewContext, build_views, tabs_for_machine
from hmi.ui.theme import set_property
from hmi.ui.widgets import SimpleLED

logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """Ventana principal HMI con sidebar de navegacion y controles."""

    def __init__(self, worker: ModbusWorker, ip: str = "192.168.0.252",
                 port: int = 502, profile_name: str = "generic_kinco",
                 machine: MachineModel | None = None):
        super().__init__()
        self._worker = worker
        self._machine = machine or MachineModel.from_json(
            CONFIG_DIR / "machines" / "ma1.json")
        self._commands = CommandRouter(worker.enqueue_write,
                                       self._machine.output_commands)
        self._mode_ctrl = MachineModeController(self._commands)
        self._alarm_ctrl = AlarmController(self._machine.alarm_items)
        self._sweep_ctrl = ServoSweepController(self._commands)
        self._ip = ip
        self._port = port
        self._profile_name = profile_name
        self._tabs = tabs_for_machine(self._machine)
        self._tabs_by_key = {tab.key: tab for tab in self._tabs}
        self._current_view = self._tabs[0].key if self._tabs else ""
        self._is_manual = True
        self._views: dict[str, QWidget] = {}
        self.setWindowTitle("HMI Industrial - Maquina Ma1")
        self.setMinimumSize(1280, 720)
        self._build_ui()
        self._connect_signals()
        self._update_outputs_mode()

    # ------------------------------------------------------------------
    # Construccion de UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self._nav = NavigationSidebar(self._tabs)
        main_layout.addWidget(self._nav)

        center = QWidget()
        center_area = QVBoxLayout(center)
        center_area.setSpacing(16)
        center_area.setContentsMargins(24, 20, 24, 20)

        center_area.addWidget(self._build_header())

        self._alarm_bar = AlarmBar()
        center_area.addWidget(self._alarm_bar)

        self._stacked = QStackedWidget()
        context = ViewContext(machine=self._machine, ip=self._ip,
                              port=self._port,
                              profile_name=self._profile_name)
        self._views = build_views(self._machine, context)
        for tab in self._tabs:
            self._stacked.addWidget(self._views[tab.key])
        center_area.addWidget(self._stacked, 1)

        main_layout.addWidget(center, 1)

        self._controls = ControlsPanel()
        main_layout.addWidget(self._controls)

        self._sensors_view = self._views.get("sensors")
        self._outputs_debug_view = self._views.get("outputs")
        self._manual_view = self._views.get("manual")
        self._servo_view = self._views.get("servo")
        self._servo_test_view = self._views.get("servo_test")
        self._diagnostics_view = self._views.get("diagnostics")
        self._settings_view = self._views.get("settings")

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setFixedHeight(56)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        title = self._tabs_by_key[self._current_view].title if self._current_view else ""
        self._page_title = QLabel(title)
        self._page_title.setProperty("role", "title")
        layout.addWidget(self._page_title)
        layout.addStretch()

        self._conn_led = SimpleLED(10)
        layout.addWidget(self._conn_led)

        self._conn_label = QLabel("PLC SIN CONEXION")
        self._conn_label.setProperty("role", "danger")
        layout.addWidget(self._conn_label)

        return header

    # ------------------------------------------------------------------
    # Señales
    # ------------------------------------------------------------------
    def _connect_signals(self) -> None:
        self._worker.data_ready.connect(self._on_data)
        self._worker.data_ready.connect(self._mode_ctrl.update_data)
        self._worker.data_ready.connect(self._alarm_ctrl.update_data)
        self._worker.connection_status.connect(self._on_connection)
        self._worker.connection_status.connect(self._mode_ctrl.set_connected)

        if self._diagnostics_view is not None:
            self._worker.raw_data_ready.connect(self._diagnostics_view.render_raw)
            self._diagnostics_view.read_requested.connect(
                self._worker.enqueue_raw_read)
            self._diagnostics_view.pause_requested.connect(self._worker.set_paused)

        self._mode_ctrl.mode_changed.connect(self._controls.set_mode)
        self._mode_ctrl.state_changed.connect(self._on_machine_mode)
        self._alarm_ctrl.alarms_changed.connect(self._alarm_bar.update_alarms)
        self._alarm_bar.alarms_cleared.connect(self._on_alarms_cleared)

        self._controls.start_requested.connect(self._commands.start)
        self._controls.stop_requested.connect(self._commands.cycle_stop)
        self._controls.reset_requested.connect(self._commands.reset)
        self._controls.mode_changed.connect(self._mode_ctrl.request_mode)
        self._controls.continuous_changed.connect(self._commands.set_continuous)
        self._controls.step_changed.connect(self._commands.set_step)
        self._controls.debug_changed.connect(self._commands.set_debug)

        if self._manual_view is not None:
            self._manual_view.step_next.connect(self._commands.step)

        if self._outputs_debug_view is not None:
            self._outputs_debug_view.output_command.connect(
                self._commands.set_output)
            self._outputs_debug_view.clear_outputs_requested.connect(
                self._commands.clear_outputs)

        if self._servo_test_view is not None:
            self._connect_servo_test()
        if self._servo_view is not None:
            self._servo_view.jog_fwd.connect(
                lambda value: self._commands.servo_jog("fwd", value))
            self._servo_view.jog_rev.connect(
                lambda value: self._commands.servo_jog("rev", value))
            self._servo_view.speed_changed.connect(self._commands.servo_speed)
            self._servo_view.position_changed.connect(self._commands.servo_target)

        if self._settings_view is not None:
            self._settings_view.profile_changed.connect(self._on_profile_changed)
            self._settings_view.save_connection.connect(self._on_save_connection)

        self._nav.view_selected.connect(self._on_view_selected)
        if self._current_view:
            self._nav.select(self._current_view)

    def _connect_servo_test(self) -> None:
        view = self._servo_test_view
        view.enable_requested.connect(self._commands.servo_enable)
        view.home_requested.connect(self._commands.servo_home)
        view.move_requested.connect(self._commands.servo_move_to)
        view.stop_requested.connect(self._commands.servo_stop)
        view.reset_state_requested.connect(self._commands.servo_reset_state)
        view.jog_requested.connect(self._commands.servo_jog_test)
        view.apply_params_requested.connect(self._commands.apply_servo_params)
        view.sweep_start_requested.connect(self._sweep_ctrl.start)
        view.sweep_cancel_requested.connect(self._sweep_ctrl.cancel)
        self._sweep_ctrl.status_changed.connect(view.set_sweep_status)
        self._sweep_ctrl.row_recorded.connect(view.add_sweep_row)
        self._sweep_ctrl.running_changed.connect(view.set_sweep_running)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    @Slot(str)
    def _on_view_selected(self, key: str) -> None:
        widget = self._views.get(key)
        if widget is None:
            return
        self._current_view = key
        self._stacked.setCurrentWidget(widget)
        self._page_title.setText(self._tabs_by_key[key].title)

    @Slot(dict)
    def _on_data(self, data: dict) -> None:
        alambre, pinza = presenters.steps_state(data)
        if self._manual_view is not None:
            self._manual_view.render(alambre, pinza)
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.render(
                presenters.outputs_state(data, self._machine.outputs))
        if self._servo_view is not None:
            self._servo_view.render(presenters.servo_status(data))
        servo_test = presenters.servo_test_status(data)
        if self._servo_test_view is not None:
            self._servo_test_view.render(servo_test)
        self._sweep_ctrl.update_position(servo_test.position)
        if self._sensors_view is not None:
            self._sensors_view.render(
                presenters.sensors_state(data, self._machine.sensor_items))

    @Slot(bool)
    def _on_connection(self, connected: bool) -> None:
        if self._settings_view is not None:
            self._settings_view.render(connected)
        self._conn_led.set_on(connected)
        self._conn_label.setText("PLC EN LINEA" if connected else "PLC SIN CONEXION")
        set_property(self._conn_label, "role", "success" if connected else "danger")

    @Slot(object)
    def _on_machine_mode(self, mode) -> None:
        self._is_manual = mode.is_manual
        self._controls.apply_mode(mode)
        self._update_outputs_mode()

    @Slot()
    def _on_alarms_cleared(self) -> None:
        self._commands.ack_alarms()
        self._alarm_ctrl.dismiss()

    def _update_outputs_mode(self) -> None:
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.set_mode(self._is_manual)

    # ------------------------------------------------------------------
    # Configuracion de conexion/perfil
    # ------------------------------------------------------------------
    @Slot(str)
    def _on_profile_changed(self, profile_path: str) -> None:
        if not profile_path:
            return
        try:
            profile = PLCProfile.from_json(profile_path)
        except (OSError, ProfileError) as exc:
            QMessageBox.critical(self, "Perfil PLC invalido", str(exc))
            return
        problems = self._machine.validate(profile)
        if problems:
            QMessageBox.critical(
                self, "Perfil incompatible",
                "El perfil no contiene los tags que necesita la maquina:\n\n- "
                + "\n- ".join(problems))
            return
        self._worker.load_new_profile(profile_path)
        self._profile_name = Path(profile_path).stem
        self._save_config_profile(self._profile_name)
        if not self._worker.isRunning():
            self._worker.start()
        logger.info("Perfil cambiado a: %s", self._worker.adapter.profile.name)

    @Slot(str, int)
    def _on_save_connection(self, ip: str, port: int) -> None:
        if not ip:
            return
        self._ip = ip
        self._port = port
        cfg = self._load_app_config()
        plc_cfg = cfg.setdefault("plc", {})
        plc_cfg["ip"] = ip
        plc_cfg["port"] = port
        self._write_app_config(cfg)
        poll_ms = cfg.get("polling", {}).get("interval_ms", 100)
        self._worker.configure(ip, port, plc_cfg.get("unit_id", 1), poll_ms)
        if not self._worker.isRunning():
            self._worker.start()
        logger.info("Conexion configurada: %s:%d", ip, port)

    def _save_config_profile(self, profile_name: str) -> None:
        cfg = self._load_app_config()
        cfg.setdefault("plc", {})["profile"] = profile_name
        self._write_app_config(cfg)

    @staticmethod
    def _load_app_config() -> dict:
        return load_app_config()

    @staticmethod
    def _write_app_config(cfg: dict) -> None:
        save_app_config(cfg)
