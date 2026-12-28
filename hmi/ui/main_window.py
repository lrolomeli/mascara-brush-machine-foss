"""Ventana principal del HMI industrial."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Slot
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from hmi.api.auth import LoginLimiter, auth_from_config, verify_pin
from hmi.app_config import CONFIG_DIR, load_app_config, save_app_config
from hmi.comms.modbus_worker import ModbusWorker
from hmi.comms.plc_adapter import PLCProfile, ProfileError
from hmi.logic import presenters
from hmi.logic.alarms import AlarmController
from hmi.logic.commands import CommandRouter
from hmi.logic.machine import MachineModel
from hmi.logic.machine_mode import MachineModeController
from hmi.logic.view_models import MachineMode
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
        self._ip = ip
        self._port = port
        self._profile_name = profile_name
        self._tabs = tabs_for_machine(self._machine)
        self._tabs_by_key = {tab.key: tab for tab in self._tabs}
        self._current_view = self._tabs[0].key if self._tabs else ""
        self._is_manual = False
        self._manual_authorized = False
        self._connected = False
        self._mode = MachineMode(is_manual=False, in_reset=True)
        auth_inicial = auth_from_config(self._load_app_config())
        self._limiter = LoginLimiter(
            auth_inicial.max_attempts, auth_inicial.lockout_seconds)
        self._views: dict[str, QWidget] = {}
        self.setWindowTitle("HMI Industrial - Maquina Ma1")
        self.setMinimumSize(1024, 600)
        self._build_ui()
        self._connect_signals()
        self._update_outputs_mode()
        self._refresh_controls()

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

        # Con escalado 150% (1280x720 logicos) el contenido puede no caber:
        # un scroll evita que las vistas se amontonen o se recorten.
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidget(self._stacked)
        center_area.addWidget(self._scroll, 1)

        main_layout.addWidget(center, 1)

        self._controls = ControlsPanel()
        main_layout.addWidget(self._controls)

        self._sensors_view = self._views.get("sensors")
        self._outputs_debug_view = self._views.get("outputs")
        self._manual_view = self._views.get("manual")
        self._servo_view = self._views.get("servo")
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
        self._controls.mode_changed.connect(self._on_mode_requested)

        if self._manual_view is not None:
            self._manual_view.step_next.connect(self._commands.step)
            self._manual_view.step_jump.connect(self._commands.step_jump)
            self._manual_view.reset_sequence.connect(self._commands.reset)
            self._manual_view.debug_mode_changed.connect(
                self._commands.set_step)

        if self._outputs_debug_view is not None:
            self._outputs_debug_view.output_command.connect(
                self._commands.set_output)
            self._outputs_debug_view.clear_outputs_requested.connect(
                self._commands.clear_outputs)

        if self._servo_view is not None:
            self._connect_servo()

        if self._settings_view is not None:
            self._settings_view.profile_changed.connect(self._on_profile_changed)
            self._settings_view.save_connection.connect(self._on_save_connection)

        self._nav.view_selected.connect(self._on_view_selected)
        if self._current_view:
            self._nav.select(self._current_view)

    def _connect_servo(self) -> None:
        view = self._servo_view
        view.enable_requested.connect(self._commands.servo_enable)
        view.home_requested.connect(self._commands.servo_home)
        view.move_requested.connect(self._commands.servo_move_to)
        view.stop_requested.connect(self._commands.servo_stop)
        view.reset_state_requested.connect(self._commands.servo_reset_state)
        view.speed_apply_requested.connect(self._commands.set_servo_maxf)
        view.disabled_changed.connect(self._commands.set_servo_disabled)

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
        if self._manual_view is not None:
            self._manual_view.render(presenters.steps_state(data))
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.render(
                presenters.outputs_state(data, self._machine.outputs))
        if self._servo_view is not None:
            self._servo_view.render(presenters.servo_test_status(data))
        if self._sensors_view is not None:
            self._sensors_view.render(
                presenters.sensors_state(data, self._machine.sensor_items))

    @Slot(bool)
    def _on_connection(self, connected: bool) -> None:
        self._connected = connected
        if not connected:
            self._manual_authorized = False
        if self._settings_view is not None:
            self._settings_view.render(connected)
        self._conn_led.set_on(connected)
        self._conn_label.setText("PLC EN LINEA" if connected else "PLC SIN CONEXION")
        set_property(self._conn_label, "role", "success" if connected else "danger")
        self._refresh_controls()
        self._update_outputs_mode()

    @Slot(object)
    def _on_machine_mode(self, mode) -> None:
        self._mode = mode
        self._is_manual = mode.is_manual
        if not mode.is_manual:
            self._manual_authorized = False
        self._refresh_controls()
        self._update_outputs_mode()
        if self._manual_view is not None:
            self._manual_view.apply_mode(mode)

    def _refresh_controls(self) -> None:
        self._controls.apply_mode(
            self._mode, connected=self._connected,
            manual_authorized=self._manual_authorized)

    @Slot(str)
    def _on_mode_requested(self, mode: str) -> None:
        """El operario pidio un modo; MANUAL exige PIN de operario."""
        if mode == "MANUAL" and not self._manual_authorized:
            if not self._authorize_manual():
                # El toggle no debe quedar marcado si se cancela el PIN.
                self._controls.set_mode(self._mode_ctrl.current_mode)
                return
            self._manual_authorized = True
        elif mode != "MANUAL":
            self._manual_authorized = False
        self._mode_ctrl.request_mode(mode)
        self._refresh_controls()
        self._update_outputs_mode()

    def _authorize_manual(self) -> bool:
        cfg = self._load_app_config()
        auth = auth_from_config(cfg)
        if not auth.operator_pin_hash:
            QMessageBox.information(
                self, "PIN no configurado",
                "El modo MANUAL está protegido y todavía no hay PIN.\n\n"
                "Ejecuta en una terminal del HMI:\n"
                "    .venv/bin/python -m hmi.api --set-pin")
            return False
        restante = self._limiter.blocked_for("panel")
        if restante > 0:
            QMessageBox.warning(
                self, "Espera antes de reintentar",
                f"Demasiados intentos fallidos. Espera {int(restante) + 1} s.")
            return False
        pin, ok = QInputDialog.getText(
            self, "Modo MANUAL",
            "Introduce el PIN de operario:", QLineEdit.EchoMode.Password)
        if not ok or not pin:
            return False
        if verify_pin(pin, auth.operator_pin_hash):
            self._limiter.reset("panel")
            return True
        self._limiter.fail("panel")
        QMessageBox.warning(
            self, "PIN incorrecto",
            "El PIN no es correcto. No se ha cambiado el modo.")
        return False

    @Slot()
    def _on_alarms_cleared(self) -> None:
        self._commands.ack_alarms()
        self._alarm_ctrl.dismiss()

    def _update_outputs_mode(self) -> None:
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.set_access(
                self._is_manual, self._manual_authorized)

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
