"""Vista de prueba del servomotor (pulsos + direccion + enable).

Pensada para el programa `plc/referencia/test_servo/test_servo.il`:
  - Entradas: IN_POSITION (I0.0), HOME_SENSOR (I0.1).
  - Salidas:  SERVO_PULSE (Q0.0), SERVO_DIR (Q0.2), SERVO_ENABLE (Q0.3).
  - Comandos: CMD_ENABLE/HOME/MOVE/JOG_FWD/JOG_REV/STOP (memorias %M / %V).
  - Parametros: SERVO_MINF/MAXF/TIME/POS/DIRC/MODE (holding registers).

Solo presentacion: emite intenciones semanticas y renderiza el estado
recibido.

Secciones navegables: Control (estado, comandos, movimiento relativo y MAXF)
y Avanzado (MINF/TIME/DIRC/MODE/HOME/JOG).
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.view_models import ServoTestStatus
from hmi.ui.widgets import (
    IndustrialButton,
    SectionFrame,
    ServoPositionDisplay,
    SimpleLED,
)


class ServoTestView(QWidget):
    """Vista de prueba de servo (estado + comandos + parametros)."""

    enable_requested = Signal(bool)
    home_requested = Signal()
    move_requested = Signal(int)
    stop_requested = Signal()
    reset_state_requested = Signal()
    jog_requested = Signal(str, bool)
    speed_apply_requested = Signal(int)
    advanced_params_requested = Signal(int, int, int, int)

    MAXF_MIN = 5000
    MAXF_MAX = 30000
    STEP = 1000

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_section = 0
        self._sections: list[QWidget] = []
        self._position = 0
        self._build_ui()

    # ------------------------------------------------------------------
    # Construccion de UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(12)

        self._btn_up = self._nav_button("▲")
        self._btn_up.clicked.connect(self._on_nav_up)
        nav_layout.addWidget(self._btn_up)

        self._section_title = QLabel("CONTROL")
        self._section_title.setProperty("role", "itemTitle")
        self._section_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav_layout.addWidget(self._section_title, stretch=1)

        self._btn_down = self._nav_button("▼")
        self._btn_down.clicked.connect(self._on_nav_down)
        nav_layout.addWidget(self._btn_down)

        root.addLayout(nav_layout)

        self._container = QVBoxLayout()
        self._container.setSpacing(15)
        root.addLayout(self._container, stretch=1)

        self._build_control_section()
        self._build_params_section()

        self._show_section(0)
        root.addStretch()

    def _nav_button(self, text: str) -> QPushButton:
        btn = QPushButton(text)
        btn.setProperty("variant", "secondary")
        btn.setFixedSize(64, 56)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _build_control_section(self) -> None:
        section = QWidget(self)
        section.setVisible(False)
        layout = QHBoxLayout(section)
        layout.setSpacing(16)

        status_column = QVBoxLayout()
        status_column.setSpacing(15)

        self._display_pos = ServoPositionDisplay("Posicion actual (pulsos)")
        status_column.addStretch()
        status_column.addWidget(self._display_pos)
        status_column.addWidget(self._build_inputs_frame())
        status_column.addWidget(self._build_outputs_frame())
        status_column.addStretch()

        layout.addLayout(status_column, 1)

        right = QVBoxLayout()
        right.setSpacing(12)
        right.addWidget(self._build_control_frame())
        right.addWidget(self._build_move_frame())
        right.addWidget(self._build_speed_frame())
        right.addStretch()
        layout.addLayout(right, 1)

        self._sections.append(section)
        self._container.addWidget(section)

    def _build_params_section(self) -> None:
        section = QWidget(self)
        section.setVisible(False)
        layout = QVBoxLayout(section)
        layout.setSpacing(15)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self._build_params_frame())
        self._sections.append(section)
        self._container.addWidget(section)

    def _build_inputs_frame(self) -> SectionFrame:
        frame = SectionFrame("Entradas")
        layout = frame.content_layout

        row = QHBoxLayout()
        row.setSpacing(25)
        self._led_inpos = SimpleLED(18)
        row.addWidget(self._led_inpos)
        row.addWidget(self._label("IN POSITION (I0.0)"))

        self._led_home = SimpleLED(18)
        row.addWidget(self._led_home)
        row.addWidget(self._label("HOME (I0.1)"))
        row.addStretch()
        layout.addLayout(row)

        status_row = QHBoxLayout()
        status_row.setSpacing(12)
        self._status_label = self._label("ESTADO: OFF")
        status_row.addWidget(self._status_label)
        self._led_fault = SimpleLED(18)
        status_row.addWidget(self._led_fault)
        status_row.addWidget(self._label("FALLO SERVO"))
        status_row.addStretch()
        layout.addLayout(status_row)
        return frame

    def _build_outputs_frame(self) -> SectionFrame:
        frame = SectionFrame("Estado de salidas")
        layout = frame.content_layout

        row = QHBoxLayout()
        row.setSpacing(25)
        self._led_dir = SimpleLED(18)
        row.addWidget(self._led_dir)
        row.addWidget(self._label("DIRECCION (Q0.2)"))

        self._led_enable = SimpleLED(18)
        row.addWidget(self._led_enable)
        row.addWidget(self._label("ENABLE (Q0.3)"))
        row.addStretch()
        layout.addLayout(row)
        return frame

    def _build_control_frame(self) -> SectionFrame:
        frame = SectionFrame("Comandos")
        layout = frame.content_layout
        layout.setSpacing(20)

        grid = QGridLayout()
        grid.setSpacing(12)

        self._btn_enable = IndustrialButton("ENABLE", "start", 200, 80,
                                            checkable=True)
        self._btn_enable.toggled.connect(self.enable_requested.emit)
        grid.addWidget(self._btn_enable, 0, 0)

        self._btn_stop = IndustrialButton("STOP", "red_stop", 200, 80)
        self._btn_stop.clicked.connect(self.stop_requested.emit)
        grid.addWidget(self._btn_stop, 0, 1)

        self._btn_reset_fault = IndustrialButton("RESET ESTADO", "neutral", 200, 64)
        self._btn_reset_fault.clicked.connect(self.reset_state_requested.emit)
        grid.addWidget(self._btn_reset_fault, 1, 0, 1, 2)

        layout.addLayout(grid)
        return frame

    def _build_move_frame(self) -> SectionFrame:
        frame = SectionFrame("Movimiento relativo")
        layout = frame.content_layout
        layout.setSpacing(10)

        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self._label("Pulsos"))
        self._sp_pulses = self._spin(0, 10_000_000, 0)
        self._sp_pulses.setSuffix(" pulsos")
        self._sp_pulses.valueChanged.connect(self._update_target)
        row.addWidget(self._sp_pulses)
        self._btn_pulses_minus = IndustrialButton("-1000", "neutral", 110, 52)
        self._btn_pulses_minus.clicked.connect(
            lambda: self._step_pulses(-self.STEP))
        row.addWidget(self._btn_pulses_minus)
        self._btn_pulses_plus = IndustrialButton("+1000", "neutral", 110, 52)
        self._btn_pulses_plus.clicked.connect(
            lambda: self._step_pulses(self.STEP))
        row.addWidget(self._btn_pulses_plus)
        row.addStretch()
        layout.addLayout(row)

        dir_row = QHBoxLayout()
        dir_row.setSpacing(10)
        dir_row.addWidget(self._label("Direccion"))
        self._dir_combo = QComboBox()
        self._dir_combo.addItem("+ (adelante)", 1)
        self._dir_combo.addItem("- (atras)", -1)
        self._dir_combo.currentIndexChanged.connect(self._update_target)
        self._dir_combo.setMinimumHeight(44)
        dir_row.addWidget(self._dir_combo)
        self._target_label = self._label("Destino: 0 pulsos")
        dir_row.addWidget(self._target_label, stretch=1)
        layout.addLayout(dir_row)

        self._btn_move = IndustrialButton("MOVER", "start", 220, 64)
        self._btn_move.setEnabled(False)
        self._btn_move.clicked.connect(self._on_move)
        layout.addWidget(self._btn_move)
        return frame

    def _build_speed_frame(self) -> SectionFrame:
        frame = SectionFrame("Velocidad maxima (MAXF)")
        layout = frame.content_layout
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self._label("MAXF"))
        self._sp_maxf = self._spin(self.MAXF_MIN, self.MAXF_MAX, self.MAXF_MIN)
        self._sp_maxf.setSuffix(" Hz")
        row.addWidget(self._sp_maxf)
        self._btn_maxf_minus = IndustrialButton("-1000", "neutral", 110, 52)
        self._btn_maxf_minus.clicked.connect(
            lambda: self._step_maxf(-self.STEP))
        row.addWidget(self._btn_maxf_minus)
        self._btn_maxf_plus = IndustrialButton("+1000", "neutral", 110, 52)
        self._btn_maxf_plus.clicked.connect(
            lambda: self._step_maxf(self.STEP))
        row.addWidget(self._btn_maxf_plus)
        self._btn_speed_apply = IndustrialButton("APLICAR", "neutral", 180, 56)
        self._btn_speed_apply.clicked.connect(self._on_speed_apply)
        row.addWidget(self._btn_speed_apply)
        row.addStretch()
        layout.addLayout(row)
        return frame

    def _build_params_frame(self) -> SectionFrame:
        frame = SectionFrame("Avanzado (parametros del PLC)")
        layout = frame.content_layout
        layout.setSpacing(10)

        grid = QGridLayout()
        grid.setSpacing(10)

        self._sp_minf = self._spin(125, self.MAXF_MAX, 500)
        self._sp_time = self._spin(1, 60000, 200)
        self._sp_dirc = self._spin(0, 1, 0)
        self._sp_mode = self._spin(0, 1, 1)

        self._add_param(grid, 0, 0, "MINF (Hz)", self._sp_minf)
        self._add_param(grid, 0, 1, "TIME (rampa, ms)", self._sp_time)
        self._add_param(grid, 0, 2, "DIRC (home)", self._sp_dirc)
        self._add_param(grid, 0, 3, "MODE (home)", self._sp_mode)
        layout.addLayout(grid)

        row = QHBoxLayout()
        row.setSpacing(10)

        self._btn_home = IndustrialButton("HOME", "neutral", 170, 56)
        self._btn_home.clicked.connect(self.home_requested.emit)
        row.addWidget(self._btn_home)

        self._btn_jog_rev = IndustrialButton("JOG -", "pause", 150, 56)
        self._btn_jog_rev.pressed.connect(
            lambda: self.jog_requested.emit("rev", True))
        self._btn_jog_rev.released.connect(
            lambda: self.jog_requested.emit("rev", False))
        row.addWidget(self._btn_jog_rev)

        self._btn_jog_fwd = IndustrialButton("JOG +", "start", 150, 56)
        self._btn_jog_fwd.pressed.connect(
            lambda: self.jog_requested.emit("fwd", True))
        self._btn_jog_fwd.released.connect(
            lambda: self.jog_requested.emit("fwd", False))
        row.addWidget(self._btn_jog_fwd)

        self._btn_apply = IndustrialButton("APLICAR AVANZADO", "neutral", 240, 56)
        self._btn_apply.clicked.connect(self._on_advanced_apply)
        row.addWidget(self._btn_apply)
        row.addStretch()
        layout.addLayout(row)
        return frame

    def _label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        return lbl

    def _spin(self, lo: int, hi: int, default: int) -> QSpinBox:
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(default)
        sp.setMinimumWidth(120)
        return sp

    def _add_param(self, grid: QGridLayout, row: int, col: int,
                   text: str, widget: QSpinBox) -> None:
        cell = QVBoxLayout()
        cell.addWidget(self._label(text))
        cell.addWidget(widget)
        grid.addLayout(cell, row, col)

    # ------------------------------------------------------------------
    # Navegacion por secciones
    # ------------------------------------------------------------------
    def _show_section(self, index: int) -> None:
        for i, section in enumerate(self._sections):
            section.setVisible(i == index)

        titles = ["CONTROL", "AVANZADO"]
        self._section_title.setText(titles[index])
        self._current_section = index

    def _on_nav_up(self) -> None:
        new_index = (self._current_section - 1) % len(self._sections)
        self._show_section(new_index)

    def _on_nav_down(self) -> None:
        new_index = (self._current_section + 1) % len(self._sections)
        self._show_section(new_index)

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _on_move(self) -> None:
        pulsos = self._sp_pulses.value()
        if pulsos <= 0:
            return
        signo = int(self._dir_combo.currentData() or 1)
        self.move_requested.emit(self._position + signo * pulsos)

    def _step_pulses(self, delta: int) -> None:
        self._sp_pulses.setValue(max(0, self._sp_pulses.value() + delta))

    def _step_maxf(self, delta: int) -> None:
        self._sp_maxf.setValue(
            max(self.MAXF_MIN,
                min(self.MAXF_MAX, self._sp_maxf.value() + delta)))

    def _update_target(self, *_args) -> None:
        signo = int(self._dir_combo.currentData() or 1)
        destino = self._position + signo * self._sp_pulses.value()
        self._target_label.setText(f"Destino: {destino} pulsos")

    def _on_speed_apply(self) -> None:
        self.speed_apply_requested.emit(self._sp_maxf.value())

    def _on_advanced_apply(self) -> None:
        minf = min(self._sp_minf.value(), self._sp_maxf.value())
        self._sp_minf.setValue(minf)
        self.advanced_params_requested.emit(
            minf,
            self._sp_time.value(),
            self._sp_dirc.value(),
            self._sp_mode.value(),
        )

    # ------------------------------------------------------------------
    # Render (llamado por el presentador / controladores)
    # ------------------------------------------------------------------
    def render(self, status: ServoTestStatus) -> None:
        self._led_inpos.set_on(status.in_position)
        self._led_home.set_on(status.home)
        self._led_dir.set_on(status.direction)
        self._led_enable.set_on(status.enable)
        self._led_fault.set_on(status.fault)
        names = {0: "OFF", 1: "IDLE", 2: "HOME", 3: "MOVE",
                 4: "JOG", 5: "STOP", 9: "FALLO"}
        self._status_label.setText(
            f"ESTADO: {names.get(status.status, '?')}")
        self._display_pos.set_value(status.position)
        self._position = status.position
        self._update_target()
        self._btn_move.setEnabled(status.status == 1 and not status.fault)
