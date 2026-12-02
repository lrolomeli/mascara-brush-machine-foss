"""Vista de prueba del servomotor (pulsos + direccion + enable).

Pensada para el programa `plc/referencia/test_servo/test_servo.il`:
  - Entradas: IN_POSITION (I0.0), HOME_SENSOR (I0.1).
  - Salidas:  SERVO_PULSE (Q0.0), SERVO_DIR (Q0.2), SERVO_ENABLE (Q0.3).
  - Comandos: CMD_ENABLE/HOME/MOVE/JOG_FWD/JOG_REV/STOP (memorias %M / %V).
  - Parametros: SERVO_MINF/MAXF/TIME/POS/DIRC/MODE (holding registers).

Solo presentacion: emite intenciones semanticas y renderiza el estado
recibido. La maquina de estados del barrido vive en `ServoSweepController`.

Secciones navegables: Parametros, Control (estado + comandos), Barrido.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.view_models import ServoTestStatus, SweepRow
from hmi.ui import theme
from hmi.ui.widgets import (
    IndustrialButton,
    SectionFrame,
    ServoPositionDisplay,
    SimpleLED,
)


class ServoTestView(QWidget):
    """Vista de prueba de servo (comandos + parametros + estado + barrido)."""

    enable_requested = Signal(bool)
    home_requested = Signal()
    move_requested = Signal(int)
    stop_requested = Signal()
    reset_state_requested = Signal()
    jog_requested = Signal(str, bool)
    apply_params_requested = Signal(int, int, int, int, int, int)
    sweep_start_requested = Signal(list, int, int)
    sweep_cancel_requested = Signal()

    FREQS_DEFAULT = ("5000, 7500, 10000, 15000, 20000, 30000, 40000, "
                     "50000, 70000, 100000, 150000, 200000")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_section = 0
        self._sections: list[QWidget] = []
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

        self._section_title = QLabel("PARAMETROS")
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

        self._build_params_section()
        self._build_control_section()
        self._build_sweep_section()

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
        layout.addWidget(self._build_control_frame(), 1)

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

    def _build_sweep_section(self) -> None:
        section = QWidget(self)
        section.setVisible(False)
        layout = QVBoxLayout(section)
        layout.setSpacing(15)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self._build_sweep_frame())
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

        self._btn_enable = IndustrialButton("ENABLE", "start", 200, 80)
        self._btn_enable.toggled.connect(self.enable_requested.emit)
        grid.addWidget(self._btn_enable, 0, 0)

        self._btn_home = IndustrialButton("HOME", "neutral", 200, 80)
        self._btn_home.setCheckable(False)
        self._btn_home.clicked.connect(self.home_requested.emit)
        grid.addWidget(self._btn_home, 0, 1)

        self._btn_move = IndustrialButton("MOVER", "neutral", 200, 80)
        self._btn_move.setCheckable(False)
        self._btn_move.clicked.connect(self._on_move)
        grid.addWidget(self._btn_move, 1, 0)

        self._btn_stop = IndustrialButton("STOP", "red_stop", 200, 80)
        self._btn_stop.setCheckable(False)
        self._btn_stop.clicked.connect(self.stop_requested.emit)
        grid.addWidget(self._btn_stop, 1, 1)

        self._btn_jog_rev = IndustrialButton("JOG -", "pause", 200, 80)
        self._btn_jog_rev.setCheckable(False)
        self._btn_jog_rev.pressed.connect(
            lambda: self.jog_requested.emit("rev", True))
        self._btn_jog_rev.released.connect(
            lambda: self.jog_requested.emit("rev", False))
        grid.addWidget(self._btn_jog_rev, 2, 0)

        self._btn_jog_fwd = IndustrialButton("JOG +", "start", 200, 80)
        self._btn_jog_fwd.setCheckable(False)
        self._btn_jog_fwd.pressed.connect(
            lambda: self.jog_requested.emit("fwd", True))
        self._btn_jog_fwd.released.connect(
            lambda: self.jog_requested.emit("fwd", False))
        grid.addWidget(self._btn_jog_fwd, 2, 1)

        self._btn_reset_fault = IndustrialButton("RESET ESTADO", "neutral", 200, 64)
        self._btn_reset_fault.setCheckable(False)
        self._btn_reset_fault.clicked.connect(self.reset_state_requested.emit)
        grid.addWidget(self._btn_reset_fault, 3, 0, 1, 2)

        layout.addLayout(grid)
        return frame

    def _build_params_frame(self) -> SectionFrame:
        frame = SectionFrame("Parametros (holding registers)")
        layout = frame.content_layout

        grid = QGridLayout()
        grid.setSpacing(10)

        self._sp_minf = self._spin(125, 65535, 500)
        self._sp_maxf = self._spin(125, 200000, 5000)
        self._sp_time = self._spin(1, 60000, 200)
        self._sp_pos = self._spin(-1000000, 1000000, 0)
        self._sp_dirc = self._spin(0, 1, 0)
        self._sp_mode = self._spin(0, 1, 1)

        self._add_param(grid, 0, 0, "MINF (Hz)", self._sp_minf)
        self._add_param(grid, 0, 1, "MAXF (Hz)", self._sp_maxf)
        self._add_param(grid, 0, 2, "TIME (ms)", self._sp_time)
        self._add_param(grid, 1, 0, "POS (pulsos)", self._sp_pos)
        self._add_param(grid, 1, 1, "DIRC (home)", self._sp_dirc)
        self._add_param(grid, 1, 2, "MODE (home)", self._sp_mode)
        layout.addLayout(grid)

        apply_row = QHBoxLayout()
        self._btn_apply = IndustrialButton("APLICAR PARAMETROS", "neutral", 320, 70)
        self._btn_apply.setCheckable(False)
        self._btn_apply.clicked.connect(self._on_apply_params)
        apply_row.addWidget(self._btn_apply)
        apply_row.addStretch()
        layout.addLayout(apply_row)
        return frame

    def _build_sweep_frame(self) -> SectionFrame:
        frame = SectionFrame("Barrido de frecuencia (buscar limite fiable)")
        layout = frame.content_layout
        layout.setSpacing(15)

        cfg_row = QHBoxLayout()
        cfg_row.setSpacing(15)
        cfg_row.addWidget(self._label("Frecuencias (Hz, separadas por coma)"))

        self._sweep_freqs_edit = QLineEdit(self.FREQS_DEFAULT)
        cfg_row.addWidget(self._sweep_freqs_edit, stretch=1)
        layout.addLayout(cfg_row)

        time_row = QHBoxLayout()
        time_row.setSpacing(15)
        time_row.addWidget(self._label("Tiempo por JOG (ms)"))
        self._sweep_jog_ms = self._spin(100, 10000, 1200)
        time_row.addWidget(self._sweep_jog_ms)
        time_row.addWidget(self._label("Asentamiento (ms)"))
        self._sweep_settle_ms = self._spin(50, 5000, 300)
        time_row.addWidget(self._sweep_settle_ms)
        time_row.addStretch()
        layout.addLayout(time_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(15)
        self._btn_sweep_start = IndustrialButton("INICIAR BARRIDO", "start", 260, 70)
        self._btn_sweep_start.setCheckable(False)
        self._btn_sweep_start.clicked.connect(self._on_sweep_start)
        btn_row.addWidget(self._btn_sweep_start)

        self._btn_sweep_cancel = IndustrialButton("CANCELAR", "red_stop", 200, 70)
        self._btn_sweep_cancel.setCheckable(False)
        self._btn_sweep_cancel.setEnabled(False)
        self._btn_sweep_cancel.clicked.connect(self.sweep_cancel_requested.emit)
        btn_row.addWidget(self._btn_sweep_cancel)

        self._sweep_status = self._label("Listo.")
        btn_row.addWidget(self._sweep_status, stretch=1)
        layout.addLayout(btn_row)

        self._sweep_table = QTableWidget(0, 7)
        self._sweep_table.setHorizontalHeaderLabels(
            ["MAXF (Hz)", "POS ini", "dFWD", "dREV", "retorno",
             "|dFWD|/esp", "estado"])
        self._sweep_table.verticalHeader().setVisible(False)
        self._sweep_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._sweep_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self._sweep_table.setMinimumHeight(220)
        layout.addWidget(self._sweep_table)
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

        titles = ["PARAMETROS", "CONTROL", "BARRIDO"]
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
        self.move_requested.emit(self._sp_pos.value())

    def _on_apply_params(self) -> None:
        self.apply_params_requested.emit(
            self._sp_minf.value(),
            self._sp_time.value(),
            self._sp_maxf.value(),
            self._sp_pos.value(),
            self._sp_dirc.value(),
            self._sp_mode.value(),
        )

    def _on_sweep_start(self) -> None:
        try:
            freqs = [int(x) for x in self._sweep_freqs_edit.text().split(",")
                     if x.strip()]
        except ValueError:
            self._sweep_status.setText("Lista de frecuencias invalida.")
            return
        if not freqs:
            self._sweep_status.setText("Introduce al menos una frecuencia.")
            return

        self._sweep_table.setRowCount(0)
        self.sweep_start_requested.emit(
            freqs, self._sweep_jog_ms.value(), self._sweep_settle_ms.value())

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

    def set_sweep_status(self, text: str) -> None:
        self._sweep_status.setText(text)

    def set_sweep_running(self, running: bool) -> None:
        self._btn_sweep_start.setEnabled(not running)
        self._btn_sweep_cancel.setEnabled(running)

    def add_sweep_row(self, row: SweepRow) -> None:
        index = self._sweep_table.rowCount()
        self._sweep_table.insertRow(index)
        values = [row.maxf, row.pos_ini, row.d_fwd, row.d_rev, row.retorno,
                  f"{row.ratio:.2f}", row.estado]
        for col, val in enumerate(values):
            item = QTableWidgetItem(str(val))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if row.revisar:
                item.setForeground(QBrush(QColor(theme.DANGER)))
            self._sweep_table.setItem(index, col, item)
        self._sweep_table.scrollToBottom()
