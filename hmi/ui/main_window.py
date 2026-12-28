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
from hmi.logic.view_models import MachineMode, StepsState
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
        # Contexto de operacion que define que hace la maquina por debajo.
        self._context_view = "work"
        self._context_pending: str | None = None
        self._context_token = 0
        self._context_prev_view = ""
        self._context_prev_context = "work"
        self._is_manual = False
        self._manual_authorized = False
        self._connected = False
        self._mode = MachineMode(is_manual=False, in_reset=True)
        self._last_steps = StepsState()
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
        self._update_views_state()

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

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidget(self._stacked)
        center_area.addWidget(self._scroll, 1)

        main_layout.addWidget(center, 1)

        self._controls = ControlsPanel()
        main_layout.addWidget(self._controls)

        self._work_view = self._views.get("work")
        self._debug_view = self._views.get("debug")
        self._outputs_debug_view = self._views.get("outputs")
        self._sensors_view = self._views.get("sensors")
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

        self._mode_ctrl.state_changed.connect(self._on_machine_mode)
        self._alarm_ctrl.alarms_changed.connect(self._alarm_bar.update_alarms)
        self._alarm_bar.alarms_cleared.connect(self._on_alarms_cleared)

        self._controls.stop_requested.connect(self._on_stop)
        self._controls.reset_requested.connect(self._on_reset)

        if self._work_view is not None:
            self._work_view.continuous_requested.connect(self._on_work_continuous)
            self._work_view.single_requested.connect(self._on_work_single)

        if self._debug_view is not None:
            self._debug_view.step_next.connect(self._commands.step)
            self._debug_view.step_jump.connect(self._commands.step_jump)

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
    # Navegacion y contexto de operacion
    # ------------------------------------------------------------------
    def _show_reset_needed(self) -> None:
        QMessageBox.information(
            self, "Hace falta RESET",
            "Para cambiar a esa vista la máquina debe estar en RESET.\n"
            "Pulsa RESET y vuelve a intentarlo.")

    def _can_enter_view(self, key: str) -> bool:
        if key in ("debug", "outputs", "servo"):
            if not self._mode.in_reset:
                self._show_reset_needed()
                return False
        elif key == "work":
            if (self._context_view in ("debug", "outputs", "servo")
                    and not self._mode.in_reset):
                self._show_reset_needed()
                return False
        return True

    @Slot(str)
    def _on_view_selected(self, key: str) -> None:
        if key not in self._views or key == self._current_view:
            return
        if not self._connected:
            # Sin PLC se permite visitar todas las vistas en modo consulta.
            self._show_view(key)
            self._update_views_state()
            return
        if not self._can_enter_view(key):
            self._nav.set_current(self._current_view)
            return
        if key in ("work", "debug", "outputs"):
            self._enter_operating_view(key)
        elif key == "servo":
            self._enter_servo_view()
        else:
            self._enter_observing_view(key)

    def _enter_observing_view(self, key: str) -> None:
        if self._context_view == "outputs":
            self._leave_manual_context()
        self._show_view(key)

    def _enter_servo_view(self) -> None:
        if self._context_view == "outputs":
            self._leave_manual_context()
        elif self._context_view == "debug":
            self._context_pending_token()
            self._commands.clear_outputs()
            self._commands.set_continuous(False)
            self._commands.set_step(False)
            self._mode_ctrl.request_mode("AUTOMATIC")
        self._context_view = "servo"
        self._show_view("servo")
        self._update_views_state()

    def _enter_operating_view(self, key: str) -> None:
        if key == self._context_view and self._context_pending is None:
            self._show_view(key)
            self._update_views_state()
            return
        if key == "outputs":
            self._begin_manual_entry()
        elif key == "debug":
            self._begin_context_change("debug")
        else:
            self._begin_context_change("work")

    def _begin_manual_entry(self) -> None:
        if not self._connected:
            QMessageBox.warning(
                self, "Sin conexión con el PLC",
                "No se puede activar el control manual porque no hay conexión "
                "con el PLC. Revisa el cable o Configuración.")
            self._nav.set_current(self._current_view)
            return
        if not self._confirm_manual_reset():
            self._nav.set_current(self._current_view)
            return
        if not self._authorize_manual():
            self._nav.set_current(self._current_view)
            return
        self._manual_authorized = True
        self._start_context_change("outputs")
        self._commands.reset()
        self._commands.set_continuous(False)
        self._commands.set_step(False)
        self._mode_ctrl.request_mode("MANUAL")
        self._show_view("outputs")
        self._update_views_state()

    def _begin_context_change(self, target: str) -> None:
        if not self._connected:
            QMessageBox.warning(
                self, "Sin conexión con el PLC",
                "No hay conexión con el PLC. Revisa el cable o Configuración.")
            self._nav.set_current(self._current_view)
            return
        self._start_context_change(target)
        if target == "debug":
            self._commands.clear_outputs()
            self._commands.set_continuous(False)
            self._mode_ctrl.request_mode("AUTOMATIC")
            self._commands.set_step(True)
        else:
            self._commands.clear_outputs()
            self._commands.set_continuous(False)
            self._commands.set_step(False)
            self._mode_ctrl.request_mode("AUTOMATIC")
        self._show_view(target)
        self._update_views_state()

    def _start_context_change(self, target: str) -> None:
        self._context_prev_view = self._current_view
        self._context_prev_context = self._context_view
        self._context_pending = target
        self._context_token += 1
        self._context_view = target
        QTimer.singleShot(
            3500, lambda t=self._context_token: self._on_context_timeout(t))

    def _context_pending_token(self) -> None:
        self._context_pending = None
        self._context_token += 1

    def _finish_context_change(self) -> None:
        self._context_pending = None
        self._context_token += 1
        self._update_views_state()

    def _on_context_timeout(self, token: int) -> None:
        if token != self._context_token or self._context_pending is None:
            return
        self._fail_context_change(
            "El PLC no ha confirmado el cambio de vista. Comprueba que está "
            "en RUN y conectado, y vuelve a intentarlo.")

    def _fail_context_change(self, mensaje: str) -> None:
        self._context_pending = None
        self._context_token += 1
        self._manual_authorized = False
        prev_view = self._context_prev_view
        prev_context = self._context_prev_context
        if prev_view not in self._tabs_by_key:
            prev_view = "work"
        if prev_view in ("outputs",):
            prev_view = "work"
        self._context_view = prev_context
        self._nav.set_current(prev_view)
        self._show_view(prev_view)
        self._update_views_state()
        QMessageBox.warning(self, "Cambio de vista no realizado", mensaje)

    def _leave_manual_context(self) -> None:
        self._manual_authorized = False
        self._context_pending_token()
        self._commands.clear_outputs()
        self._commands.set_continuous(False)
        self._commands.set_step(False)
        self._mode_ctrl.request_mode("AUTOMATIC")
        self._context_view = "work"

    def _show_view(self, key: str) -> None:
        widget = self._views.get(key)
        if widget is None:
            return
        self._current_view = key
        self._stacked.setCurrentWidget(widget)
        self._page_title.setText(self._tabs_by_key[key].title)

    # ------------------------------------------------------------------
    # Datos y modo efectivo del PLC
    # ------------------------------------------------------------------
    @Slot(dict)
    def _on_data(self, data: dict) -> None:
        steps = presenters.steps_state(data)
        outputs = presenters.outputs_state(data, self._machine.outputs)
        servo = presenters.servo_test_status(data)
        sensors = presenters.sensors_state(data, self._machine.sensor_items)
        self._last_steps = steps
        if self._work_view is not None:
            self._work_view.render(steps)
        if self._debug_view is not None:
            self._debug_view.render(steps)
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.render(outputs)
        if self._servo_view is not None:
            self._servo_view.render(servo)
        if self._sensors_view is not None:
            self._sensors_view.render(sensors)

    @Slot(bool)
    def _on_connection(self, connected: bool) -> None:
        self._connected = connected
        if not connected:
            self._manual_authorized = False
            self._manual_pending = False
            self._context_pending = None
            self._context_token += 1
            self._context_view = "work"
        elif (self._current_view in ("outputs", "debug")
              and self._current_view != self._context_view):
            # La vista se estaba consultando sin PLC: al reconectar no se
            # activa nada por sorpresa; se vuelve a Trabajo.
            self._nav.set_current("work")
            self._show_view("work")
        if self._settings_view is not None:
            self._settings_view.render(connected)
        self._conn_led.set_on(connected)
        self._conn_label.setText("PLC EN LINEA" if connected else "PLC SIN CONEXION")
        set_property(self._conn_label, "role", "success" if connected else "danger")
        self._update_views_state()

    @Slot(object)
    def _on_machine_mode(self, mode) -> None:
        self._mode = mode
        self._is_manual = mode.is_manual
        if self._context_pending is not None and not self._mode_ctrl.in_hold:
            target = self._context_pending
            if target == "outputs" and mode.is_manual and mode.in_reset:
                self._finish_context_change()
            elif target == "debug" and (mode.step_mode
                                        and not mode.is_manual and mode.in_reset):
                self._finish_context_change()
            elif target == "work" and (not mode.step_mode
                                       and not mode.is_manual and mode.in_reset):
                self._finish_context_change()
            elif ((target == "outputs" and not mode.is_manual)
                  or (target == "debug" and not mode.step_mode
                      and not mode.is_manual)
                  or (target == "work" and (mode.is_manual or mode.step_mode))):
                self._fail_context_change(
                    "El PLC no ha aceptado el cambio de vista.")
                return
        if (not mode.is_manual and self._context_view == "outputs"
                and self._context_pending is None):
            # El PLC salio del manual (p.ej. por E-stop/reset externo):
            # se vuelve a Trabajo para que la vista coincida con el estado.
            self._manual_authorized = False
            self._context_view = "work"
            if self._current_view == "outputs":
                self._nav.set_current("work")
                self._show_view("work")
        self._update_views_state()

    def _update_views_state(self) -> None:
        pending = self._context_pending
        self._controls.set_connected(self._connected)
        if self._work_view is not None:
            self._work_view.apply_mode(
                self._mode, pending=(pending == "work"),
                connected=self._connected)
        if self._debug_view is not None:
            self._debug_view.apply_mode(
                self._mode, pending=(pending == "debug"),
                connected=self._connected)
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.set_connected(self._connected)
            self._outputs_debug_view.set_access(
                self._is_manual, self._manual_authorized,
                pending=(pending == "outputs"))
        if self._servo_view is not None:
            self._servo_view.set_connected(self._connected)

    # ------------------------------------------------------------------
    # Comandos
    # ------------------------------------------------------------------
    @Slot()
    def _on_stop(self) -> None:
        if not self._connected:
            return
        self._commands.set_continuous(False)
        self._commands.cycle_stop()

    @Slot()
    def _on_reset(self) -> None:
        if not self._connected:
            return
        self._commands.set_continuous(False)
        self._commands.reset()

    @Slot()
    def _on_work_continuous(self) -> None:
        if not self._connected or self._context_view != "work":
            return
        self._commands.set_continuous(True)
        self._commands.start()

    @Slot()
    def _on_work_single(self) -> None:
        if not self._connected or self._context_view != "work":
            return
        self._commands.set_continuous(False)
        self._commands.start()

    def _authorize_manual(self) -> bool:
        cfg = self._load_app_config()
        auth = auth_from_config(cfg)
        self._manual_default_pin = auth.using_default_pin
        if self._outputs_debug_view is not None:
            self._outputs_debug_view.set_default_pin(self._manual_default_pin)
        if not auth.operator_pin_hash:
            QMessageBox.information(
                self, "PIN no configurado",
                "El control manual está protegido y todavía no hay PIN.\n\n"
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
            self, "Control manual",
            "Introduce el PIN de operario:", QLineEdit.EchoMode.Password)
        if not ok or not pin:
            return False
        if verify_pin(pin, auth.operator_pin_hash):
            self._limiter.reset("panel")
            return True
        self._limiter.fail("panel")
        QMessageBox.warning(
            self, "PIN incorrecto",
            "El PIN no es correcto. No se ha activado el control manual.")
        return False

    def _confirm_manual_reset(self) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Control manual de válvulas")
        box.setText("¿Entrar en Válvulas?")
        box.setInformativeText(
            "Se hará un RESET de la secuencia y la máquina dejará de producir. "
            "Al salir de esta vista se apagarán las válvulas.")
        btn_si = box.addButton(
            "ENTRAR EN VÁLVULAS", QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("CANCELAR", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)
        box.exec()
        return box.clickedButton() is btn_si

    @Slot()
    def _on_alarms_cleared(self) -> None:
        self._commands.ack_alarms()
        self._alarm_ctrl.dismiss()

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
