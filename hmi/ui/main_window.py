"""Ventana Principal del HMI Industrial.

QMainWindow con sidebar vertical izquierdo (navegacion) y derecho (controles).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from hmi.comms.modbus_worker import ModbusWorker
from hmi.logic import presenters, tags
from hmi.logic.alarms import AlarmController
from hmi.logic.commands import CommandRouter
from hmi.logic.machine_mode import MachineModeController
from hmi.logic.servo_sweep import ServoSweepController
from hmi.ui import theme
from hmi.ui.icons import icon, nav_icon
from hmi.ui.theme import set_property
from hmi.ui.widgets import IndustrialButton, ModeToggle, SimpleLED
from hmi.ui.views.manual_view import ManualView
from hmi.ui.views.outputs_debug_view import OutputsDebugView
from hmi.ui.views.servo_view import ServoView
from hmi.ui.views.sensors_view import SensorsView
from hmi.ui.views.servo_test_view import ServoTestView
from hmi.ui.views.settings_view import SettingsView

logger = logging.getLogger(__name__)

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"

TAB_NAMES = [
    ("Sensores", "sensors"),
    ("Actuadores", "outputs"),
    ("Depuracion por pasos", "manual"),
    ("Servo", "servo"),
    ("Test Servo", "servo_test"),
    ("Configuracion", "settings"),
]

TAB_LABELS = {key: label for label, key in TAB_NAMES}

NAV_LABELS = {
    "sensors": "Sensores",
    "outputs": "Salidas",
    "manual": "Pasos",
    "servo": "Servo",
    "servo_test": "Test",
    "settings": "Config",
}


class AlarmBar(QFrame):
    """Barra de alarmas en la parte superior central."""

    alarms_cleared = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._signature: tuple[str, ...] | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        self.setProperty("role", "alarm")
        self.setFixedHeight(52)

        layout = QHBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(16, 0, 10, 0)

        self._title = QLabel("ALARMAS")
        self._title.setProperty("role", "danger")
        layout.addWidget(self._title)

        self._alarm_container = QWidget()
        self._alarm_container.setProperty("role", "container")
        self._alarm_container_layout = QHBoxLayout(self._alarm_container)
        self._alarm_container_layout.setContentsMargins(0, 0, 0, 0)
        self._alarm_container_layout.setSpacing(18)
        layout.addWidget(self._alarm_container, stretch=1)

        self._btn_clear = QPushButton("Limpiar")
        self._btn_clear.setProperty("variant", "ghost")
        self._btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_clear.clicked.connect(self._on_clear_alarms)
        layout.addWidget(self._btn_clear)

        self.setVisible(False)

    def _on_clear_alarms(self) -> None:
        self.alarms_cleared.emit()
        self.setVisible(False)

    def update_alarms(self, alarms: list[dict]) -> None:
        signature = tuple(alarm["name"] for alarm in alarms)
        if signature == self._signature:
            return
        self._signature = signature

        while self._alarm_container_layout.count():
            item = self._alarm_container_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for alarm in alarms:
            label = QLabel(f"{alarm['name']}  ·  {alarm['timestamp']}")
            label.setProperty("role", "danger")
            self._alarm_container_layout.addWidget(label)

        self._alarm_container_layout.addStretch()
        self.setVisible(bool(alarms))


class MainWindow(QMainWindow):
    """Ventana principal HMI con sidebar de navegacion y controles."""

    def __init__(self, worker: ModbusWorker, ip: str = "192.168.0.252",
                 port: int = 502, profile_name: str = "generic_kinco"):
        super().__init__()
        self._worker = worker
        self._commands = CommandRouter(worker.enqueue_write)
        self._mode_ctrl = MachineModeController(self._commands)
        self._alarm_ctrl = AlarmController()
        self._sweep_ctrl = ServoSweepController(self._commands)
        self._ip = ip
        self._port = port
        self._profile_name = profile_name
        self._current_view = "sensors"
        self._is_manual = True
        self._nav_overflow = False
        self.setWindowTitle("HMI Industrial - Maquina Ma1")
        self.setMinimumSize(1280, 720)
        self._build_ui()
        self._connect_signals()
        self._update_outputs_mode()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        sidebar = self._build_sidebar()
        main_layout.addWidget(sidebar)

        center = QWidget()
        center_area = QVBoxLayout(center)
        center_area.setSpacing(16)
        center_area.setContentsMargins(24, 20, 24, 20)

        center_area.addWidget(self._build_header())

        self._alarm_bar = AlarmBar()
        center_area.addWidget(self._alarm_bar)

        self._stacked = QStackedWidget()

        self._manual_view = ManualView()
        self._servo_view = ServoView()
        self._servo_test_view = ServoTestView()
        self._sensors_view = SensorsView(tags.SENSORS)
        self._outputs_debug_view = OutputsDebugView(tags.OUTPUTS)
        self._settings_view = SettingsView(ip=self._ip, port=self._port,
                                           active_profile=self._profile_name)

        self._stacked.addWidget(self._sensors_view)
        self._stacked.addWidget(self._outputs_debug_view)
        self._stacked.addWidget(self._manual_view)
        self._stacked.addWidget(self._servo_view)
        self._stacked.addWidget(self._servo_test_view)
        self._stacked.addWidget(self._settings_view)

        center_area.addWidget(self._stacked, 1)

        main_layout.addWidget(center, 1)

        controls_panel = self._build_controls_panel()
        main_layout.addWidget(controls_panel)

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setFixedHeight(56)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self._page_title = QLabel(TAB_LABELS[self._current_view])
        self._page_title.setProperty("role", "title")
        layout.addWidget(self._page_title)
        layout.addStretch()

        self._conn_led = SimpleLED(10)
        layout.addWidget(self._conn_led)

        self._conn_label = QLabel("PLC SIN CONEXION")
        self._conn_label.setProperty("role", "danger")
        layout.addWidget(self._conn_label)

        return header

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(96)

        layout = QVBoxLayout(sidebar)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 20, 12, 16)

        title = QLabel("MA1")
        title.setProperty("role", "brandSmall")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(4)

        self._btn_nav_up = self._nav_arrow("chevron_up", "Subir")
        self._btn_nav_up.clicked.connect(self._scroll_nav_up)
        layout.addWidget(self._btn_nav_up, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._nav_scroll = QScrollArea()
        self._nav_scroll.setObjectName("navScroll")
        self._nav_scroll.setWidgetResizable(True)
        self._nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._nav_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._nav_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._nav_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._nav_list = QWidget()
        self._nav_list.setProperty("role", "container")
        nav_layout = QVBoxLayout(self._nav_list)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(8)
        nav_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._nav_buttons = {}
        for label_text, view_key in TAB_NAMES:
            btn = QToolButton()
            btn.setProperty("variant", "nav")
            btn.setText(NAV_LABELS[view_key])
            btn.setToolTip(label_text)
            btn.setIcon(nav_icon(view_key))
            btn.setIconSize(QSize(22, 22))
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setFixedSize(72, 72)
            btn.setObjectName(view_key)
            btn.toggled.connect(lambda checked, v=view_key: self._on_nav_toggled(checked, v))
            self._nav_buttons[view_key] = btn
            nav_layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._nav_scroll.setWidget(self._nav_list)
        layout.addWidget(self._nav_scroll, 1)

        self._btn_nav_down = self._nav_arrow("chevron_down", "Bajar")
        self._btn_nav_down.clicked.connect(self._scroll_nav_down)
        layout.addWidget(self._btn_nav_down, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._btn_nav_up.hide()
        self._btn_nav_down.hide()

        scroll_bar = self._nav_scroll.verticalScrollBar()
        scroll_bar.valueChanged.connect(self._schedule_nav_arrows)
        scroll_bar.rangeChanged.connect(self._schedule_nav_arrows)
        QTimer.singleShot(0, self._update_nav_arrows)

        return sidebar

    def _nav_arrow(self, icon_name: str, tooltip: str) -> QToolButton:
        btn = QToolButton()
        btn.setProperty("variant", "navArrow")
        btn.setIcon(nav_icon(icon_name, size=18))
        btn.setIconSize(QSize(18, 18))
        btn.setFixedSize(72, 48)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _schedule_nav_arrows(self, *_args) -> None:
        QTimer.singleShot(0, self._update_nav_arrows)

    def _update_nav_arrows(self) -> None:
        if not hasattr(self, "_nav_scroll"):
            return

        content_height = self._nav_list.sizeHint().height()
        viewport_height = self._nav_scroll.viewport().height()
        overflow = content_height > viewport_height

        if overflow != self._nav_overflow:
            self._nav_overflow = overflow
            self._btn_nav_up.setVisible(overflow)
            self._btn_nav_down.setVisible(overflow)

        if not overflow:
            return

        bar = self._nav_scroll.verticalScrollBar()
        self._btn_nav_up.setEnabled(bar.value() > bar.minimum())
        self._btn_nav_down.setEnabled(bar.value() < bar.maximum())

    def _scroll_nav_up(self) -> None:
        self._scroll_nav(-80)

    def _scroll_nav_down(self) -> None:
        self._scroll_nav(80)

    def _scroll_nav(self, delta: int) -> None:
        bar = self._nav_scroll.verticalScrollBar()
        bar.setValue(bar.value() + delta)

    def _build_controls_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("controlsPanel")
        panel.setFixedWidth(200)

        layout = QVBoxLayout(panel)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 20, 16, 20)

        title = QLabel("CONTROLES")
        title.setProperty("role", "section")
        layout.addWidget(title)

        self._mode_toggle = ModeToggle()
        self._mode_toggle.mode_changed.connect(self._mode_ctrl.request_mode)
        layout.addWidget(self._mode_toggle)

        layout.addSpacing(4)

        self._btn_start = IndustrialButton("INICIO", "start", 0, 96)
        self._btn_start.setCheckable(False)
        self._btn_start.setIcon(icon("play", "#ffffff"))
        self._btn_start.setIconSize(QSize(22, 22))
        self._btn_start.clicked.connect(self._commands.start)
        self._btn_start.hide()
        layout.addWidget(self._btn_start)

        self._btn_stop = IndustrialButton("PARO", "stop", 0, 96)
        self._btn_stop.setCheckable(False)
        self._btn_stop.setIcon(icon("stop", "#ffffff"))
        self._btn_stop.setIconSize(QSize(22, 22))
        self._btn_stop.clicked.connect(self._commands.cycle_stop)
        layout.addWidget(self._btn_stop)

        self._btn_reset = IndustrialButton("RESET", "reset", 0, 64)
        self._btn_reset.setCheckable(False)
        self._btn_reset.setIcon(icon("reset", theme.TEXT))
        self._btn_reset.setIconSize(QSize(22, 22))
        self._btn_reset.clicked.connect(self._commands.reset)
        layout.addWidget(self._btn_reset)

        layout.addSpacing(16)

        self._toggle_continuous = QCheckBox("CONTINUO")
        self._toggle_continuous.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_continuous.stateChanged.connect(
            lambda s: self._commands.set_continuous(s == Qt.CheckState.Checked.value)
        )
        layout.addWidget(self._toggle_continuous)
        self._toggle_continuous.hide()

        self._toggle_step = QCheckBox("PASO A PASO")
        self._toggle_step.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_step.stateChanged.connect(
            lambda s: self._commands.set_step(s == Qt.CheckState.Checked.value)
        )
        layout.addWidget(self._toggle_step)
        self._toggle_step.hide()

        self._check_debug = QCheckBox("DEBUG")
        self._check_debug.setCursor(Qt.CursorShape.PointingHandCursor)
        self._check_debug.stateChanged.connect(self._on_debug_changed)
        layout.addWidget(self._check_debug)

        layout.addStretch()

        return panel

    def _on_nav_toggled(self, checked: bool, view_key: str) -> None:
        if checked:
            self._current_view = view_key
            for key, btn in self._nav_buttons.items():
                btn.setChecked(key == view_key)
            view_index = list(self._nav_buttons.keys()).index(view_key)
            self._stacked.setCurrentIndex(view_index)
            self._page_title.setText(TAB_LABELS[view_key])
            self._update_nav_icons()

            btn = self._nav_buttons[view_key]
            QTimer.singleShot(0, lambda b=btn: self._nav_scroll.ensureWidgetVisible(b, 0, 8))

    def _update_nav_icons(self) -> None:
        for key, btn in self._nav_buttons.items():
            btn.setIcon(nav_icon(key, key == self._current_view))

    def _connect_signals(self) -> None:
        self._worker.data_ready.connect(self._on_data)
        self._worker.data_ready.connect(self._mode_ctrl.update_data)
        self._worker.data_ready.connect(self._alarm_ctrl.update_data)
        self._worker.connection_status.connect(self._on_connection)
        self._worker.connection_status.connect(self._mode_ctrl.set_connected)

        self._mode_ctrl.mode_changed.connect(self._mode_toggle.set_mode)
        self._mode_ctrl.state_changed.connect(self._on_machine_mode)
        self._alarm_ctrl.alarms_changed.connect(self._alarm_bar.update_alarms)
        self._alarm_bar.alarms_cleared.connect(self._commands.ack_alarms)

        self._manual_view.step_next.connect(self._on_step_next)

        self._outputs_debug_view.output_command.connect(self._commands.set_output)
        self._outputs_debug_view.clear_outputs_requested.connect(
            self._commands.clear_outputs)

        self._servo_test_view.enable_requested.connect(self._commands.servo_enable)
        self._servo_test_view.home_requested.connect(self._commands.servo_home)
        self._servo_test_view.move_requested.connect(self._commands.servo_move_to)
        self._servo_test_view.stop_requested.connect(self._commands.servo_stop)
        self._servo_test_view.reset_state_requested.connect(
            self._commands.servo_reset_state)
        self._servo_test_view.jog_requested.connect(self._commands.servo_jog_test)
        self._servo_test_view.apply_params_requested.connect(
            self._commands.apply_servo_params)
        self._servo_test_view.sweep_start_requested.connect(self._sweep_ctrl.start)
        self._servo_test_view.sweep_cancel_requested.connect(self._sweep_ctrl.cancel)
        self._sweep_ctrl.status_changed.connect(self._servo_test_view.set_sweep_status)
        self._sweep_ctrl.row_recorded.connect(self._servo_test_view.add_sweep_row)
        self._sweep_ctrl.running_changed.connect(
            self._servo_test_view.set_sweep_running)

        self._servo_view.jog_fwd.connect(
            lambda v: self._commands.servo_jog("fwd", v))
        self._servo_view.jog_rev.connect(
            lambda v: self._commands.servo_jog("rev", v))
        self._servo_view.speed_changed.connect(self._commands.servo_speed)
        self._servo_view.position_changed.connect(self._commands.servo_target)

        self._settings_view.profile_changed.connect(self._on_profile_changed)
        self._settings_view.save_connection.connect(self._on_save_connection)

        self._nav_buttons["sensors"].setChecked(True)
        self._update_nav_icons()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_nav_scroll"):
            QTimer.singleShot(0, self._update_nav_arrows)

    @Slot(dict)
    def _on_data(self, data: dict) -> None:
        alambre, pinza = presenters.steps_state(data)
        self._manual_view.render(alambre, pinza)
        self._outputs_debug_view.render(presenters.outputs_state(data))
        self._servo_view.render(presenters.servo_status(data))
        servo_test = presenters.servo_test_status(data)
        self._servo_test_view.render(servo_test)
        self._sweep_ctrl.update_position(servo_test.position)
        self._sensors_view.render(presenters.sensors_state(data))

    @Slot(bool)
    def _on_connection(self, connected: bool) -> None:
        self._settings_view.render(connected)
        self._conn_led.set_on(connected)
        self._conn_label.setText("PLC EN LINEA" if connected else "PLC SIN CONEXION")
        set_property(self._conn_label, "role", "success" if connected else "danger")

    @Slot()
    def _on_step_next(self) -> None:
        self._commands.step()

    @Slot(object)
    def _on_machine_mode(self, mode) -> None:
        self._is_manual = mode.is_manual
        self._mode_toggle.setEnabled(mode.in_reset)
        self._btn_start.setVisible(not mode.is_manual)
        self._toggle_continuous.setVisible(not mode.is_manual)
        self._toggle_step.setVisible(not mode.is_manual)
        self._check_debug.setVisible(mode.is_manual)
        self._check_debug.setEnabled(mode.debug_enabled)
        if mode.continuous and self._check_debug.isChecked():
            self._check_debug.setChecked(False)
        self._update_outputs_mode()

    def _on_debug_changed(self, state: int) -> None:
        self._commands.set_debug(state == Qt.CheckState.Checked.value)

    def _update_outputs_mode(self) -> None:
        self._outputs_debug_view.set_mode(self._is_manual)

    @staticmethod
    def _parse_value(raw: str) -> bool | int:
        low = raw.strip().lower()
        if low in ("true", "1", "on"):
            return True
        if low in ("false", "0", "off"):
            return False
        try:
            return int(raw)
        except ValueError:
            return 0

    @Slot(str)
    def _on_profile_changed(self, profile_path: str) -> None:
        if not profile_path:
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
        path = CONFIG_DIR / "app_config.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    @staticmethod
    def _write_app_config(cfg: dict) -> None:
        path = CONFIG_DIR / "app_config.json"
        path.write_text(json.dumps(cfg, indent=4) + "\n", encoding="utf-8")
