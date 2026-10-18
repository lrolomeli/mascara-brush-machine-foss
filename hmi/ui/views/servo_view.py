"""Vista de Control de Servomotor.

Secciones navegables: Posicion, Jog, Velocidad.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from hmi.ui.widgets import IndustrialButton, SectionFrame, ServoPositionDisplay, join_dint


class ServoView(QWidget):
    """Vista de control del servomotor con navegacion por secciones."""

    jog_fwd = Signal(bool)
    jog_rev = Signal(bool)
    speed_changed = Signal(int)
    position_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_section = 0
        self._sections = []
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(12)

        self._btn_up = self._nav_button("▲")
        self._btn_up.clicked.connect(self._on_nav_up)
        nav_layout.addWidget(self._btn_up)

        self._section_title = QLabel("POSICION")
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

        self._build_position_section()
        self._build_jog_section()
        self._build_speed_section()

        self._show_section(0)
        root.addStretch()

    def _nav_button(self, text: str) -> QPushButton:
        btn = QPushButton(text)
        btn.setProperty("variant", "secondary")
        btn.setFixedSize(64, 56)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _build_position_section(self) -> None:
        section = QWidget(self)
        section.setVisible(False)
        layout = QVBoxLayout(section)
        layout.setSpacing(15)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        pos_frame = SectionFrame("Posicion Actual vs Objetivo", section)
        pl = pos_frame.content_layout

        displays_row = QHBoxLayout()
        displays_row.setSpacing(30)
        self._display_actual = ServoPositionDisplay("Actual")
        displays_row.addWidget(self._display_actual)

        self._display_target = ServoPositionDisplay("Objetivo")
        displays_row.addWidget(self._display_target)
        pl.addLayout(displays_row)

        layout.addWidget(pos_frame)

        slider_frame = SectionFrame("Ajustar Posicion Target", section)
        sl = slider_frame.content_layout

        slider_row = QHBoxLayout()
        slider_row.setSpacing(15)

        self._pos_slider = QSlider(Qt.Orientation.Horizontal)
        self._pos_slider.setRange(0, 10000)
        self._pos_slider.setMinimumHeight(48)
        self._pos_slider.valueChanged.connect(self._on_pos_changed)
        slider_row.addWidget(self._pos_slider, stretch=1)

        self._pos_value_label = QLabel("0")
        self._pos_value_label.setProperty("role", "valueSmall")
        self._pos_value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pos_value_label.setMinimumWidth(96)
        slider_row.addWidget(self._pos_value_label)

        sl.addLayout(slider_row)
        layout.addWidget(slider_frame)

        self._sections.append(section)
        self._container.addWidget(section)

    def _build_jog_section(self) -> None:
        section = QWidget(self)
        section.setVisible(False)
        layout = QVBoxLayout(section)
        layout.setSpacing(15)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        jog_frame = SectionFrame("Jog (Mantener Presionado)", section)
        jl = jog_frame.content_layout

        buttons_row = QHBoxLayout()
        buttons_row.setSpacing(40)

        self._btn_jog_rev = IndustrialButton("<<< JOG", "stop", 200, 96)
        self._btn_jog_rev.setCheckable(False)
        self._btn_jog_rev.pressed.connect(lambda: self.jog_rev.emit(True))
        self._btn_jog_rev.released.connect(lambda: self.jog_rev.emit(False))
        buttons_row.addWidget(self._btn_jog_rev)

        buttons_row.addStretch()

        self._btn_jog_fwd = IndustrialButton("JOG >>>", "start", 200, 96)
        self._btn_jog_fwd.setCheckable(False)
        self._btn_jog_fwd.pressed.connect(lambda: self.jog_fwd.emit(True))
        self._btn_jog_fwd.released.connect(lambda: self.jog_fwd.emit(False))
        buttons_row.addWidget(self._btn_jog_fwd)

        jl.addLayout(buttons_row)
        layout.addWidget(jog_frame)

        torque_frame = SectionFrame("Torque", section)
        tl = torque_frame.content_layout

        torque_row = QHBoxLayout()
        self._display_torque = ServoPositionDisplay("Torque Actual")
        torque_row.addWidget(self._display_torque)
        torque_row.addStretch()
        tl.addLayout(torque_row)

        layout.addWidget(torque_frame)

        self._sections.append(section)
        self._container.addWidget(section)

    def _build_speed_section(self) -> None:
        section = QWidget(self)
        section.setVisible(False)
        layout = QVBoxLayout(section)
        layout.setSpacing(15)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        speed_frame = SectionFrame("Velocidad", section)
        sl = speed_frame.content_layout

        speed_row = QHBoxLayout()
        speed_row.setSpacing(15)

        self._speed_slider = QSlider(Qt.Orientation.Horizontal)
        self._speed_slider.setRange(0, 3000)
        self._speed_slider.setValue(500)
        self._speed_slider.setMinimumHeight(48)
        self._speed_slider.valueChanged.connect(self._on_speed_changed)
        speed_row.addWidget(self._speed_slider, stretch=1)

        self._speed_label = QLabel("500 RPM")
        self._speed_label.setProperty("role", "valueSmall")
        self._speed_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._speed_label.setMinimumWidth(120)
        speed_row.addWidget(self._speed_label)

        sl.addLayout(speed_row)
        layout.addWidget(speed_frame)

        actual_speed_frame = SectionFrame("Velocidad Actual", section)
        asl = actual_speed_frame.content_layout

        actual_row = QHBoxLayout()
        self._display_speed = ServoPositionDisplay("Velocidad")
        actual_row.addWidget(self._display_speed)
        actual_row.addStretch()
        asl.addLayout(actual_row)

        layout.addWidget(actual_speed_frame)

        self._sections.append(section)
        self._container.addWidget(section)

    def _show_section(self, index: int) -> None:
        for i, section in enumerate(self._sections):
            section.setVisible(i == index)

        titles = ["POSICION", "JOG", "VELOCIDAD"]
        self._section_title.setText(titles[index])
        self._current_section = index

    def _on_nav_up(self) -> None:
        new_index = (self._current_section - 1) % len(self._sections)
        self._show_section(new_index)

    def _on_nav_down(self) -> None:
        new_index = (self._current_section + 1) % len(self._sections)
        self._show_section(new_index)

    def _on_speed_changed(self, value: int) -> None:
        self._speed_label.setText(f"{value} RPM")
        self.speed_changed.emit(value)

    def _on_pos_changed(self, value: int) -> None:
        self._pos_value_label.setText(str(value))
        self.position_changed.emit(value)

    def update_data(self, data: dict) -> None:
        self._display_actual.set_value(self._read_dint(data, "SERVO_POSACT",
                                                      "SERVO_POS_ACTUAL"))
        self._display_target.set_value(self._read_dint(data, "SERVO_POS",
                                                       "SERVO_POS_TARGET"))
        self._display_speed.set_value(data.get("SERVO_ACTUAL_SPEED", 0))
        self._display_torque.set_value(data.get("SERVO_TORQUE", 0))

    @staticmethod
    def _read_dint(data: dict, pair_prefix: str, fallback_tag: str) -> int:
        """Lee un DINT de dos words (LO/HI); si no existe, usa el tag simple."""
        lo = data.get(f"{pair_prefix}_LO")
        hi = data.get(f"{pair_prefix}_HI")
        if lo is not None and hi is not None:
            return join_dint(int(lo), int(hi))
        return data.get(fallback_tag, 0)
