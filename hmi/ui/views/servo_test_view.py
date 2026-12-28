"""Vista de control del servomotor (pestana Servo).

Sustituye a las antiguas pestanas "Servo" y "Test Servo". Una sola pagina:

  - Estado: posicion, entradas, salidas y estado del servo.
  - Control: ENABLE, STOP, HOME y RESET ESTADO.
  - Movimiento relativo por pulsos (ajuste grueso +-1000 y fino
    +-1/+-10/+-100, direccion +/-) y velocidad MAXF.

Los parametros avanzados (MINF/TIME/DIRC/MODE) y el jog ya no se exponen.
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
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
    """Vista de control del servo (estado + comandos + movimiento relativo)."""

    enable_requested = Signal(bool)
    home_requested = Signal()
    move_requested = Signal(int)
    stop_requested = Signal()
    reset_state_requested = Signal()
    speed_apply_requested = Signal(int)
    disabled_changed = Signal(bool)

    MAXF_MIN = 5000
    MAXF_MAX = 30000
    MAXF_DEFAULT = 30000
    STEP = 1000
    DISABLED_HOLD_SECONDS = 0.5

    def __init__(self, parent=None):
        super().__init__(parent)
        self._position = 0
        self._disabled = False
        self._connected = True
        self._disabled_hold_until = 0.0
        self._last_status = ServoTestStatus()
        self._build_ui()

    # ------------------------------------------------------------------
    # Construccion de UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(0, 0, 0, 0)

        self._chk_disabled = QCheckBox("SERVO NO INSTALADO (sin servo)")
        self._chk_disabled.toggled.connect(self._on_disabled_toggled)

        self._disabled_banner = QLabel(
            "SERVO NO INSTALADO: alarmas y comandos de servo ignorados")
        self._disabled_banner.setProperty("role", "banner")
        self._disabled_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._disabled_banner.hide()

        layout = QHBoxLayout()
        layout.setSpacing(16)

        status_column = QVBoxLayout()
        status_column.setSpacing(15)
        status_column.addWidget(self._chk_disabled)
        status_column.addWidget(self._disabled_banner)

        self._display_pos = ServoPositionDisplay("Posicion actual (pulsos)")
        status_column.addStretch()
        status_column.addWidget(self._display_pos)
        status_column.addWidget(self._build_status_frame())
        status_column.addWidget(self._build_control_frame())
        status_column.addStretch()

        layout.addLayout(status_column, 1)

        right = QVBoxLayout()
        right.setSpacing(12)
        right.addWidget(self._build_move_frame())
        right.addWidget(self._build_speed_frame())
        right.addStretch()
        layout.addLayout(right, 1)

        root.addLayout(layout, 1)
        root.addStretch()
        self._servo_controls = [
            widget for widget in self.findChildren(QWidget)
            if isinstance(widget, (QPushButton, QSpinBox, QComboBox))
            and widget is not self._chk_disabled
        ]
        self._apply_disabled(False)

    def _build_status_frame(self) -> SectionFrame:
        frame = SectionFrame("Estado del servo")
        layout = frame.content_layout
        layout.setSpacing(8)

        row_in = QHBoxLayout()
        row_in.setSpacing(10)
        self._led_inpos = SimpleLED(18)
        row_in.addWidget(self._led_inpos)
        row_in.addWidget(self._label("IN POSITION (I0.2)"))
        row_in.addSpacing(18)
        self._led_home = SimpleLED(18)
        row_in.addWidget(self._led_home)
        row_in.addWidget(self._label("HOME (I0.1)"))
        row_in.addStretch()
        layout.addLayout(row_in)

        row_out = QHBoxLayout()
        row_out.setSpacing(10)
        self._led_dir = SimpleLED(18)
        row_out.addWidget(self._led_dir)
        row_out.addWidget(self._label("DIRECCION (Q0.2)"))
        row_out.addSpacing(18)
        self._led_enable = SimpleLED(18)
        row_out.addWidget(self._led_enable)
        row_out.addWidget(self._label("ENABLE (Q0.3)"))
        row_out.addStretch()
        layout.addLayout(row_out)

        row_state = QHBoxLayout()
        row_state.setSpacing(10)
        self._status_label = self._label("ESTADO: OFF")
        row_state.addWidget(self._status_label)
        row_state.addStretch()
        self._led_fault = SimpleLED(18)
        row_state.addWidget(self._led_fault)
        row_state.addWidget(self._label("FALLO SERVO"))
        layout.addLayout(row_state)
        return frame

    def _build_control_frame(self) -> SectionFrame:
        frame = SectionFrame("Comandos")
        layout = frame.content_layout
        layout.setSpacing(12)

        grid = QGridLayout()
        grid.setSpacing(12)

        self._btn_enable = IndustrialButton("ENABLE", "start", 0, 80,
                                            checkable=True)
        self._btn_enable.toggled.connect(self.enable_requested.emit)
        grid.addWidget(self._btn_enable, 0, 0)

        self._btn_stop = IndustrialButton("STOP", "red_stop", 0, 80)
        self._btn_stop.clicked.connect(self.stop_requested.emit)
        grid.addWidget(self._btn_stop, 0, 1)

        self._btn_home = IndustrialButton("HOME", "neutral", 0, 64)
        self._btn_home.clicked.connect(self.home_requested.emit)
        grid.addWidget(self._btn_home, 1, 0)

        self._btn_reset_fault = IndustrialButton("RESET ESTADO", "neutral", 0, 64)
        self._btn_reset_fault.clicked.connect(self.reset_state_requested.emit)
        grid.addWidget(self._btn_reset_fault, 1, 1)

        layout.addLayout(grid)
        return frame

    def _build_move_frame(self) -> SectionFrame:
        frame = SectionFrame("Movimiento relativo")
        layout = frame.content_layout
        layout.setSpacing(10)

        pulses_row = QHBoxLayout()
        pulses_row.setSpacing(10)
        pulses_row.addWidget(self._label("Pulsos"))
        self._sp_pulses = self._spin(0, 10_000_000, 0)
        self._sp_pulses.valueChanged.connect(self._update_target)
        pulses_row.addWidget(self._sp_pulses, 1)
        self._btn_pulses_minus = IndustrialButton("-1000", "neutral", 90, 52)
        self._btn_pulses_minus.clicked.connect(
            lambda: self._step_pulses(-self.STEP))
        pulses_row.addWidget(self._btn_pulses_minus)
        self._btn_pulses_plus = IndustrialButton("+1000", "neutral", 90, 52)
        self._btn_pulses_plus.clicked.connect(
            lambda: self._step_pulses(self.STEP))
        pulses_row.addWidget(self._btn_pulses_plus)
        layout.addLayout(pulses_row)

        layout.addWidget(self._label("Ajuste fino"))
        fine_grid = QGridLayout()
        fine_grid.setSpacing(10)
        for i, delta in enumerate((-100, -10, -1, 1, 10, 100)):
            texto = f"{delta:+d}"
            fine_grid.addWidget(self._fine_button(texto, delta), i // 3, i % 3)
        layout.addLayout(fine_grid)

        self._target_label = self._label("Destino: 0 pulsos")
        dir_row = QHBoxLayout()
        dir_row.setSpacing(10)
        dir_row.addWidget(self._label("Direccion"))
        self._dir_combo = QComboBox()
        self._dir_combo.addItem("Horario (CW)", 1)
        self._dir_combo.addItem("Antihorario (CCW)", -1)
        self._dir_combo.currentIndexChanged.connect(self._update_target)
        self._dir_combo.setMinimumHeight(44)
        dir_row.addWidget(self._dir_combo, 1)
        dir_row.addSpacing(12)
        dir_row.addWidget(self._target_label)
        layout.addLayout(dir_row)

        self._btn_move = IndustrialButton("MOVER", "start", 220, 64)
        self._btn_move.setEnabled(False)
        self._btn_move.clicked.connect(self._on_move)
        layout.addWidget(self._btn_move)
        return frame

    def _fine_button(self, texto: str, delta: int) -> IndustrialButton:
        btn = IndustrialButton(texto, "neutral", 100, 48)
        btn.clicked.connect(lambda: self._step_pulses(delta))
        return btn

    def _build_speed_frame(self) -> SectionFrame:
        frame = SectionFrame("Velocidad maxima (MAXF)")
        layout = frame.content_layout
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self._label("MAXF"))
        self._sp_maxf = self._spin(self.MAXF_MIN, self.MAXF_MAX,
                                   self.MAXF_DEFAULT)
        self._sp_maxf.setSuffix(" Hz")
        row.addWidget(self._sp_maxf, 1)
        self._btn_maxf_minus = IndustrialButton("-1000", "neutral", 100, 52)
        self._btn_maxf_minus.clicked.connect(
            lambda: self._step_maxf(-self.STEP))
        row.addWidget(self._btn_maxf_minus)
        self._btn_maxf_plus = IndustrialButton("+1000", "neutral", 100, 52)
        self._btn_maxf_plus.clicked.connect(
            lambda: self._step_maxf(self.STEP))
        row.addWidget(self._btn_maxf_plus)
        row.addStretch()
        layout.addLayout(row)

        apply_row = QHBoxLayout()
        self._btn_speed_apply = IndustrialButton("APLICAR", "neutral", 160, 56)
        self._btn_speed_apply.clicked.connect(self._on_speed_apply)
        apply_row.addWidget(self._btn_speed_apply)
        layout.addLayout(apply_row)
        return frame

    def _label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        return lbl

    def _spin(self, lo: int, hi: int, default: int) -> QSpinBox:
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(default)
        sp.setMinimumWidth(90)
        # Sin flechas: el ajuste se hace con los botones +- de al lado.
        sp.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        return sp

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _on_disabled_toggled(self, checked: bool) -> None:
        self._disabled_hold_until = (
            time.monotonic() + self.DISABLED_HOLD_SECONDS)
        self._disabled = checked
        self._apply_disabled(checked)
        self.disabled_changed.emit(checked)

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        self._apply_disabled(self._disabled)

    def _apply_disabled(self, disabled: bool) -> None:
        self._disabled_banner.setVisible(disabled)
        if not self._connected:
            for widget in self._servo_controls:
                widget.setEnabled(False)
            self._btn_move.setEnabled(False)
            self._chk_disabled.setEnabled(False)
            return
        for widget in self._servo_controls:
            widget.setEnabled(not disabled)
        if disabled:
            self._status_label.setText("ESTADO: SIN USO")
            self._btn_move.setEnabled(False)
            blocked = self._btn_enable.blockSignals(True)
            self._btn_enable.setChecked(False)
            self._btn_enable.blockSignals(blocked)
        else:
            self._btn_move.setEnabled(
                self._last_status.status == 1
                and not self._last_status.fault)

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

    # ------------------------------------------------------------------
    # Render (llamado por el presentador / controladores)
    # ------------------------------------------------------------------
    def render(self, status: ServoTestStatus) -> None:
        self._last_status = status
        hold = time.monotonic() < self._disabled_hold_until
        if not hold:
            if self._chk_disabled.isChecked() != status.disabled:
                blocked = self._chk_disabled.blockSignals(True)
                self._chk_disabled.setChecked(status.disabled)
                self._chk_disabled.blockSignals(blocked)
            self._disabled = status.disabled

        disabled = self._disabled
        if disabled:
            self._led_inpos.set_on(False)
            self._led_home.set_on(False)
            self._led_dir.set_on(False)
            self._led_enable.set_on(False)
            self._led_fault.set_on(False)
            self._status_label.setText("ESTADO: SIN USO")
        else:
            self._led_inpos.set_on(status.in_position)
            self._led_home.set_on(status.home)
            self._led_dir.set_on(status.direction)
            self._led_enable.set_on(status.enable)
            self._led_fault.set_on(status.fault)
            names = {0: "OFF", 1: "IDLE", 2: "HOME", 3: "MOVE",
                     4: "JOG", 5: "STOP", 9: "FALLO"}
            self._status_label.setText(
                f"ESTADO: {names.get(status.status, '?')}")
        self._apply_disabled(disabled)
        if not self._connected:
            self._chk_disabled.setEnabled(False)
        elif disabled:
            self._chk_disabled.setEnabled(True)
        else:
            activo = status.enable or status.status in (2, 3, 4)
            self._chk_disabled.setEnabled(not activo)
        self._display_pos.set_value(status.position)
        self._position = status.position
        self._update_target()
