"""Ventana principal del HMI industrial."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QTimer, Slot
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
        self._manual_pending = False
        self._manual_pending_token = 0
        self._last_valves_on = 0
        self._connected = False
        self._mode = MachineMode(is_manual=False, in_reset=True)
        auth_inicial = auth_from_config(self._load_app_config())
        self._manual_default_pin = auth_inicial.using_default_pin
        self._limiter = LoginLimiter(
            auth_inicial.max_attempts, auth_inicial.lockout_seconds)
        self._views: dict[str, QWidget] = {}
        self.setWindowTitle("HMI Industrial - Maquina Ma1")
        self.setMinimumSize(1024, 600)
        self._build_ui()
        self._connect_signals()
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.set_default_pin(self._manual_default_pin)
        if self._dashboard_view is not None:
            self._dashboard_view.set_default_pin_warning(
                self._manual_default_pin)
        self._update_outputs_mode()
        self._refresh_controls()
        self._update_mode_badge()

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
        self._dashboard_view = self._views.get("dashboard")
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

        self._mode_label = QLabel("MODO AUTOMÁTICO")
        self._mode_label.setProperty("role", "accent")
        layout.addWidget(self._mode_label)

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

        self._mode_ctrl.state_changed.connect(self._on_machine_mode)
        self._alarm_ctrl.alarms_changed.connect(self._alarm_bar.update_alarms)
        self._alarm_bar.alarms_cleared.connect(self._on_alarms_cleared)

        self._controls.start_requested.connect(self._commands.start)
        self._controls.stop_requested.connect(self._commands.cycle_stop)
        self._controls.reset_requested.connect(self._commands.reset)

        if self._dashboard_view is not None:
            self._dashboard_view.step_next.connect(self._commands.step)
            self._dashboard_view.step_jump.connect(self._commands.step_jump)
            self._dashboard_view.reset_sequence.connect(self._commands.reset)
            self._dashboard_view.debug_mode_changed.connect(
                self._commands.set_step)
            self._dashboard_view.view_requested.connect(
                self._on_dashboard_view_requested)

        if self._outputs_debug_view is not None:
            self._outputs_debug_view.output_command.connect(
                self._commands.set_output)
            self._outputs_debug_view.clear_outputs_requested.connect(
                self._commands.clear_outputs)
            self._outputs_debug_view.manual_requested.connect(
                self._on_manual_requested)
            self._outputs_debug_view.automatic_requested.connect(
                self._on_automatic_requested)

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

    @Slot(str)
    def _on_dashboard_view_requested(self, key: str) -> None:
        if key in self._tabs_by_key:
            self._nav.select(key)

    @Slot(dict)
    def _on_data(self, data: dict) -> None:
        steps = presenters.steps_state(data)
        outputs = presenters.outputs_state(data, self._machine.outputs)
        servo = presenters.servo_test_status(data)
        sensors = presenters.sensors_state(data, self._machine.sensor_items)
        if self._dashboard_view is not None:
            self._dashboard_view.render(steps)
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.render(outputs)
        if self._servo_view is not None:
            self._servo_view.render(servo)
        if self._sensors_view is not None:
            self._sensors_view.render(sensors)
        self._update_dashboard_summaries(sensors, outputs, servo)

    def _update_dashboard_summaries(self, sensors, outputs, servo) -> None:
        if self._dashboard_view is None:
            return
        activos = sum(1 for item in sensors if item.on)
        self._dashboard_view.set_quick_summary(
            "sensors", f"{activos} de {len(sensors)} activos")
        self._last_valves_on = sum(
            1 for item in outputs if item.on or item.actual)
        self._update_valve_summary()
        if servo.disabled:
            servo_txt = "Sin servo"
        elif servo.fault:
            servo_txt = "Fallo"
        else:
            servo_txt = f"Posición {servo.position}"
        self._dashboard_view.set_quick_summary("servo", servo_txt)

    def _update_valve_summary(self) -> None:
        if self._dashboard_view is None:
            return
        modo = "manual" if self._is_manual else "automático"
        self._dashboard_view.set_quick_summary(
            "outputs", f"{self._last_valves_on} activas · {modo}")
        self._dashboard_view.set_quick_summary(
            "diagnostics", "Lecturas técnicas")
        self._dashboard_view.set_quick_summary(
            "settings", "IP y perfil")

    def _update_mode_badge(self) -> None:
        if not self._connected:
            texto, role = "SIN CONEXIÓN", "danger"
        elif self._is_manual:
            texto, role = "MODO MANUAL", "warning"
        else:
            texto, role = "MODO AUTOMÁTICO", "accent"
        self._mode_label.setText(texto)
        set_property(self._mode_label, "role", role)

    @Slot(bool)
    def _on_connection(self, connected: bool) -> None:
        self._connected = connected
        if not connected:
            self._manual_authorized = False
            self._manual_pending = False
            self._manual_pending_token += 1
        if self._settings_view is not None:
            self._settings_view.render(connected)
        self._conn_led.set_on(connected)
        self._conn_label.setText("PLC EN LINEA" if connected else "PLC SIN CONEXION")
        set_property(self._conn_label, "role", "success" if connected else "danger")
        self._refresh_controls()
        self._update_outputs_mode()
        self._update_mode_badge()

    @Slot(object)
    def _on_machine_mode(self, mode) -> None:
        self._mode = mode
        self._is_manual = mode.is_manual
        if self._manual_pending and not self._mode_ctrl.in_hold:
            if mode.is_manual and mode.in_reset:
                self._manual_pending = False
                self._manual_pending_token += 1
            elif not mode.is_manual:
                # El PLC no acepto el cambio: se vuelve a pedir autorizacion.
                self._manual_pending = False
                self._manual_authorized = False
                self._manual_pending_token += 1
        if not mode.is_manual:
            self._manual_authorized = False
        self._refresh_controls()
        self._update_outputs_mode()
        self._update_mode_badge()
        self._update_valve_summary()
        if self._dashboard_view is not None:
            self._dashboard_view.apply_mode(mode)

    def _refresh_controls(self) -> None:
        self._controls.apply_mode(self._mode, connected=self._connected)

    @Slot()
    def _on_manual_requested(self) -> None:
        """Pide entrar/desbloquear el modo manual desde la pestana Valvulas."""
        if not self._connected:
            QMessageBox.warning(
                self, "Sin conexión con el PLC",
                "No se puede activar el modo manual porque no hay conexión "
                "con el PLC. Revisa el cable o Configuración.")
            return
        if self._is_manual:
            if self._manual_pending:
                return
            if not self._manual_authorized:
                if self._authorize_manual():
                    self._manual_authorized = True
                    self._update_outputs_mode()
                    self._refresh_controls()
            return
        if self._manual_pending:
            return
        if not self._confirm_manual_reset():
            return
        if not self._authorize_manual():
            return
        self._manual_authorized = True
        self._manual_pending = True
        self._manual_pending_token += 1
        token = self._manual_pending_token
        self._commands.reset()
        self._mode_ctrl.request_mode("MANUAL")
        self._update_outputs_mode()
        self._refresh_controls()
        QTimer.singleShot(
            3500, lambda t=token: self._on_manual_timeout(t))

    @Slot()
    def _on_automatic_requested(self) -> None:
        """Sale del modo manual y vuelve a automatico."""
        if not self._is_manual and not self._manual_pending:
            return
        if self._is_manual and not self._mode.in_reset:
            QMessageBox.information(
                self, "Pulsa RESET",
                "Para volver a AUTOMÁTICO la secuencia debe estar en RESET. "
                "Pulsa RESET y vuelve a intentarlo.")
            return
        self._manual_pending_token += 1
        self._manual_pending = False
        self._manual_authorized = False
        self._commands.clear_outputs()
        self._mode_ctrl.request_mode("AUTOMATIC")
        self._update_outputs_mode()
        self._refresh_controls()

    def _on_manual_timeout(self, token: int) -> None:
        if token != self._manual_pending_token or not self._manual_pending:
            return
        self._manual_pending = False
        self._manual_authorized = False
        self._update_outputs_mode()
        self._refresh_controls()
        QMessageBox.warning(
            self, "Modo manual no activado",
            "El PLC no ha confirmado el modo manual. Comprueba que está en "
            "RUN y conectado, y vuelve a intentarlo.")

    def _confirm_manual_reset(self) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Activar modo manual")
        box.setText("¿Activar el modo manual?")
        box.setInformativeText(
            "Se hará un RESET de la secuencia: la máquina dejará de producir "
            "hasta que vuelvas a AUTOMÁTICO.")
        btn_si = box.addButton(
            "ACTIVAR MANUAL", QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("CANCELAR", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)
        box.exec()
        return box.clickedButton() is btn_si

    def _authorize_manual(self) -> bool:
        cfg = self._load_app_config()
        auth = auth_from_config(cfg)
        self._manual_default_pin = auth.using_default_pin
        if self._dashboard_view is not None:
            self._dashboard_view.set_default_pin_warning(
                self._manual_default_pin)
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.set_default_pin(self._manual_default_pin)
        if not auth.operator_pin_hash:
            QMessageBox.information(
                self, "PIN no configurado",
                "El modo manual está protegido y todavía no hay PIN.\n\n"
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
            self, "Modo manual",
            "Introduce el PIN de operario:", QLineEdit.EchoMode.Password)
        if not ok or not pin:
            return False
        if verify_pin(pin, auth.operator_pin_hash):
            self._limiter.reset("panel")
            return True
        self._limiter.fail("panel")
        QMessageBox.warning(
            self, "PIN incorrecto",
            "El PIN no es correcto. No se ha activado el modo manual.")
        return False

    @Slot()
    def _on_alarms_cleared(self) -> None:
        self._commands.ack_alarms()
        self._alarm_ctrl.dismiss()

    def _update_outputs_mode(self) -> None:
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.set_access(
                self._is_manual, self._manual_authorized,
                pending=self._manual_pending)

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
