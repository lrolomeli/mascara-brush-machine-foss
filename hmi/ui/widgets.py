"""Widgets industriales reutilizables para HMI tactil.

Los estilos viven en `hmi.ui.theme`; aqui solo se declaran propiedades
semanticas para que la hoja de estilos global decida la apariencia.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from hmi.ui import theme
from hmi.ui.theme import set_property


def split_dint(value: int) -> tuple[int, int]:
    """Divide un entero de 32 bits con signo en (word_bajo, word_alto)."""
    v = value & 0xFFFFFFFF
    return v & 0xFFFF, (v >> 16) & 0xFFFF


def join_dint(lo: int, hi: int) -> int:
    """Recombina dos words en un entero de 32 bits con signo."""
    v = ((hi & 0xFFFF) << 16) | (lo & 0xFFFF)
    if v & 0x80000000:
        v -= 0x100000000
    return v


class StatusLED(QWidget):
    """Indicador LED circular con label."""

    def __init__(self, label: str = "", color_off: str = theme.BORDER_STRONG,
                 color_on: str = theme.SUCCESS, size: int = 24, parent=None):
        super().__init__(parent)
        self._on = False
        self._color_off = QColor(color_off)
        self._color_on = QColor(color_on)
        self._size = size
        self._label_text = label

        self.setFixedSize(size + 10, size + 30 if label else size)

    def set_on(self, on: bool) -> None:
        if on == self._on:
            return
        self._on = on
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self._color_on if self._on else self._color_off
        painter.setPen(QPen(QColor(theme.BORDER), 1))
        painter.setBrush(QBrush(color))
        painter.drawEllipse(5, 2, self._size, self._size)
        painter.end()

        if self._label_text:
            painter2 = QPainter(self)
            painter2.setPen(QPen(QColor(theme.MUTED)))
            painter2.setFont(QFont("Inter", 8))
            painter2.drawText(0, self._size + 4, self.width(), 20,
                              Qt.AlignmentFlag.AlignHCenter, self._label_text)
            painter2.end()


class SimpleLED(QWidget):
    """LED circular simple y pequeno para indicadores de estado."""

    def __init__(self, size: int = 14, parent=None):
        super().__init__(parent)
        self._on = False
        self._size = size
        self._color_on = QColor(theme.SUCCESS)
        self._color_off = QColor(theme.BORDER_STRONG)
        self.setFixedSize(size, size)

    def set_on(self, on: bool) -> None:
        if on == self._on:
            return
        self._on = on
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = self._color_on if self._on else self._color_off
        painter.setPen(QPen(QColor(theme.BORDER), 1))
        painter.setBrush(QBrush(color))
        painter.drawEllipse(0, 0, self._size, self._size)
        painter.end()


class IndustrialButton(QPushButton):
    """Boton tactil industrial grande con variantes semanticas."""

    VARIANTS = {
        "primary": "primary",
        "start": "primary",
        "neutral": "secondary",
        "reset": "secondary",
        "stop": "danger",
        "red_stop": "danger",
        "emergency": "danger",
        "pause": "warning",
        "cycle_stop": "warning",
    }

    def __init__(self, label: str, style: str = "neutral",
                 min_width: int = 160, min_height: int = 72, parent=None):
        super().__init__(label, parent)
        self.setProperty("variant", self.VARIANTS.get(style, "secondary"))
        self.setMinimumSize(min_width, min_height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(True)


class CircularButton(QPushButton):
    """Boton circular para controles industriales."""

    VARIANTS = {
        "start": "primary",
        "stop": "danger",
        "reset": "secondary",
        "red_stop": "warning",
    }

    def __init__(self, label: str, style: str = "reset", size: int = 120, parent=None):
        super().__init__(label, parent)
        self.setProperty("variant", self.VARIANTS.get(style, "secondary"))
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(True)
        self.setStyleSheet("border-radius: 999px;")


class ModeToggle(QWidget):
    """Selector vertical entre MANUAL y AUTOMATIC."""

    mode_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "container")
        self._current_mode = "MANUAL"
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        frame = QFrame()
        frame.setProperty("role", "segmented")
        outer.addWidget(frame)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self._btn_manual = QPushButton("MANUAL")
        self._btn_auto = QPushButton("AUTOMATIC")

        group = QButtonGroup(self)
        group.setExclusive(True)
        for button, mode in ((self._btn_manual, "MANUAL"),
                             (self._btn_auto, "AUTOMATIC")):
            button.setProperty("variant", "segment")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Expanding,
                                 QSizePolicy.Policy.Preferred)
            button.clicked.connect(lambda _checked=False, m=mode: self._on_clicked(m))
            group.addButton(button)
            layout.addWidget(button)

        self._btn_manual.setChecked(True)

    def _on_clicked(self, mode: str) -> None:
        if mode == self._current_mode:
            return
        self._current_mode = mode
        self.mode_changed.emit(mode)

    def set_mode(self, mode: str) -> None:
        if mode == self._current_mode:
            return
        self._current_mode = mode
        self._btn_manual.blockSignals(True)
        self._btn_auto.blockSignals(True)
        self._btn_manual.setChecked(mode == "MANUAL")
        self._btn_auto.setChecked(mode == "AUTOMATIC")
        self._btn_manual.blockSignals(False)
        self._btn_auto.blockSignals(False)

    def current_mode(self) -> str:
        return self._current_mode

    def setEnabled(self, enabled: bool) -> None:
        if enabled == self.isEnabled():
            return
        super().setEnabled(enabled)


class ValveToggle(QWidget):
    """Toggle de valvula neumatica con LED implicito en el estado."""

    toggled_signal = Signal(int, bool)

    def __init__(self, valve_number: int, label: str | None = None, parent=None):
        super().__init__(parent)
        self.setProperty("role", "container")
        self._number = valve_number
        self._active = False

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)
        layout.setContentsMargins(0, 0, 0, 0)

        self._btn = QPushButton("OFF")
        self._btn.setProperty("variant", "tile")
        self._btn.setMinimumSize(100, 64)
        self._btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn.setCheckable(True)
        self._btn.toggled.connect(self._on_toggled)
        layout.addWidget(self._btn)

        self._lbl = QLabel(label or f"Salida {valve_number}")
        self._lbl.setProperty("role", "muted")
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self._lbl)

    def set_label_text(self, text: str) -> None:
        self._lbl.setText(text)

    def set_button_text(self, text: str) -> None:
        self._btn.setText(text)

    def _on_toggled(self, checked: bool) -> None:
        self._active = checked
        self._btn.setText("ON" if checked else "OFF")
        self.toggled_signal.emit(self._number, checked)

    def set_state(self, active: bool) -> None:
        if active == self._active:
            return
        self._active = active
        self._btn.blockSignals(True)
        self._btn.setChecked(active)
        self._btn.blockSignals(False)
        self._btn.setText("ON" if active else "OFF")

    def setEnabled(self, enabled: bool) -> None:
        if enabled == self.isEnabled():
            return
        super().setEnabled(enabled)


class ServoPositionDisplay(QFrame):
    """Display numerico grande tipo HMI industrial para posicion servo."""

    def __init__(self, label: str = "Posicion", parent=None):
        super().__init__(parent)
        self.setProperty("role", "card")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)
        layout.setContentsMargins(18, 14, 18, 14)

        title = QLabel(label.upper())
        title.setProperty("role", "section")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(title)

        self._value_label = QLabel("0")
        self._value_label.setProperty("role", "value")
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._value_label)

    def set_value(self, value: int | float) -> None:
        text = f"{value:,}" if isinstance(value, int) else str(value)
        self._value_label.setText(text)


class SectionFrame(QFrame):
    """Tarjeta con titulo para agrupar controles en vistas."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setProperty("role", "card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)

        self._layout = QVBoxLayout(self)
        self._layout.setSpacing(12)
        self._layout.setContentsMargins(18, 16, 18, 18)

        header = QLabel(title.upper())
        header.setProperty("role", "section")
        self._layout.addWidget(header)

    @property
    def content_layout(self) -> QVBoxLayout:
        return self._layout


class AlarmIcon(QWidget):
    """Icono dibujado con QPainter para hormonas/sensores."""

    ICON_BRUSH = "brush"
    ICON_PRESSURE = "pressure"
    ICON_CHECK = "check"
    ICON_WARNING = "warning"

    def __init__(self, icon_type: str, size: int = 80, parent=None):
        super().__init__(parent)
        self._icon_type = icon_type
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.MUTED), 2))
        painter.setBrush(QBrush(QColor(theme.MUTED)))

        if self._icon_type == self.ICON_BRUSH:
            self._draw_brush(painter)
        elif self._icon_type == self.ICON_PRESSURE:
            self._draw_pressure(painter)
        elif self._icon_type == self.ICON_CHECK:
            self._draw_check(painter)
        elif self._icon_type == self.ICON_WARNING:
            self._draw_warning(painter)

        painter.end()

    def _draw_brush(self, painter: QPainter) -> None:
        s = self._size
        painter.setPen(QPen(QColor(theme.TEXT), 2))
        painter.setBrush(QBrush(QColor(theme.BORDER_STRONG)))

        brush_width = s * 0.7
        brush_height = s * 0.3
        brush_x = (s - brush_width) / 2
        brush_y = s * 0.55
        painter.drawRect(int(brush_x), int(brush_y), int(brush_width), int(brush_height))

        painter.setBrush(QBrush(QColor(theme.MUTED)))
        painter.setPen(QPen(QColor(theme.MUTED), 1))
        bristle_count = 8
        bristle_width = brush_width / (bristle_count + 1)
        for i in range(bristle_count):
            bx = brush_x + bristle_width * (i + 0.5)
            painter.drawLine(int(bx), int(brush_y), int(bx), int(brush_y - s * 0.45))

    def _draw_pressure(self, painter: QPainter) -> None:
        s = self._size
        cx, cy = s / 2, s / 2
        radius = s * 0.3

        painter.setPen(QPen(QColor(theme.TEXT), 2))
        painter.setBrush(QBrush(QColor(theme.SURFACE_ALT)))
        painter.drawEllipse(int(cx - radius), int(cy - radius), int(radius * 2), int(radius * 2))

        painter.setBrush(QBrush(QColor(theme.BORDER_STRONG)))
        inner_radius = radius * 0.5
        painter.drawEllipse(int(cx - inner_radius), int(cy - inner_radius),
                           int(inner_radius * 2), int(inner_radius * 2))

        painter.setPen(QPen(QColor(theme.DANGER), 2))
        arrow_len = radius * 0.4
        painter.drawLine(int(cx), int(cy - radius + 5), int(cx), int(cy - radius - arrow_len))

        painter.setPen(QPen(QColor(theme.MUTED), 1.5))
        for angle in range(0, 360, 45):
            import math
            rad = math.radians(angle)
            x1 = cx + (radius + 3) * math.cos(rad)
            y1 = cy + (radius + 3) * math.sin(rad)
            x2 = cx + (radius + 10) * math.cos(rad)
            y2 = cy + (radius + 10) * math.sin(rad)
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

    def _draw_check(self, painter: QPainter) -> None:
        s = self._size
        cx, cy = s / 2, s / 2
        radius = s * 0.4

        painter.setBrush(QBrush(QColor(theme.SUCCESS_SOFT)))
        painter.setPen(QPen(QColor(theme.SUCCESS), 2))
        painter.drawEllipse(int(cx - radius), int(cy - radius), int(radius * 2), int(radius * 2))

        painter.setPen(QPen(QColor(theme.SUCCESS), 4))
        painter.drawLine(int(cx - radius * 0.3), int(cy), int(cx - radius * 0.05), int(cy + radius * 0.3))
        painter.drawLine(int(cx - radius * 0.05), int(cy + radius * 0.3), int(cx + radius * 0.4), int(cy - radius * 0.25))

    def _draw_warning(self, painter: QPainter) -> None:
        s = self._size
        cx, cy = s / 2, s / 2
        size = s * 0.4

        points = [
            (cx, cy - size),
            (cx + size * 0.866, cy + size * 0.5),
            (cx - size * 0.866, cy + size * 0.5),
        ]
        painter.setBrush(QBrush(QColor(theme.WARNING)))
        painter.setPen(QPen(QColor(theme.WARNING), 2))
        painter.drawPolygon(*points)

        painter.setPen(QPen(QColor(theme.BG), 3))
        painter.drawLine(int(cx), int(cy - size * 0.3), int(cx), int(cy + size * 0.1))
        painter.drawEllipse(int(cx - 3), int(cy + size * 0.25), 6, 6)


class AlarmCard(QFrame):
    """Card de alarma grande y visible con icono y texto condicional."""

    def __init__(self, name: str, normal_text: str, alarm_text: str,
                 sensor_icon: str, parent=None):
        super().__init__(parent)
        self.setProperty("role", "card")
        self.setProperty("state", "unknown")
        self._is_alarm = False
        self._sensor_icon = sensor_icon
        self._normal_text = normal_text
        self._alarm_text = alarm_text

        self.setMinimumSize(220, 200)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(10)

        self._icon = AlarmIcon(sensor_icon, 80)
        layout.addWidget(self._icon, alignment=Qt.AlignmentFlag.AlignCenter)

        self._name_label = QLabel(name)
        self._name_label.setProperty("role", "itemTitle")
        self._name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._name_label)

        self._status_label = QLabel(normal_text)
        self._status_label.setProperty("role", "success")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status_label)

        self.set_normal()

    def set_normal(self) -> None:
        self._is_alarm = False
        self._icon._icon_type = AlarmIcon.ICON_CHECK
        self._icon.update()
        self._status_label.setText(self._normal_text)
        set_property(self, "state", "ok")
        set_property(self._status_label, "role", "success")

    def set_alarm(self) -> None:
        self._is_alarm = True
        self._icon._icon_type = AlarmIcon.ICON_WARNING
        self._icon.update()
        self._status_label.setText(self._alarm_text)
        set_property(self, "state", "alarm")
        set_property(self._status_label, "role", "danger")

    def set_unknown(self) -> None:
        self._is_alarm = False
        self._icon._icon_type = self._sensor_icon
        self._icon.update()
        self._status_label.setText("—")
        set_property(self, "state", "unknown")
        set_property(self._status_label, "role", "muted")


class MachineStateDisplay(QFrame):
    """Display de estado de maquina con pasos y descripciones."""

    ALAMBRE_DESCRIPTIONS = {
        0: "Esperando Inicio",
        10: "Cuchilla Atras",
        20: "Cizalla Activa",
        30: "Cuchilla Adelante",
        40: "Empujando Alambre",
        50: "Lengüeta Posición",
        60: "Pinza Adelante",
        70: "Posicionando",
        80: "Ciclo Terminado",
    }

    PINZA_DESCRIPTIONS = {
        0: "Esperando",
        10: "Cierre Chucks",
        20: "Pinza Fuera",
        30: "Giro Motor",
        40: "Rasurando",
        50: "Rasurado Listo",
        60: "Tijera Arriba",
        70: "Cortando",
        80: "Cierre Tijera",
        90: "Cepillado Cortado",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "card")
        self.setMinimumHeight(200)

        main_layout = QVBoxLayout(self)
        main_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(18, 16, 18, 18)

        self._status_label = QLabel("ESPERANDO")
        self._status_label.setProperty("role", "title")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self._status_label)

        steps_layout = QHBoxLayout()
        steps_layout.setSpacing(16)

        alambre_frame = self._make_step_frame("ALAMBRE")
        self._alambre_step = alambre_frame.findChild(QLabel, "step_value")
        self._alambre_desc = alambre_frame.findChild(QLabel, "step_desc")
        steps_layout.addWidget(alambre_frame)

        pinza_frame = self._make_step_frame("PINZA")
        self._pinza_step = pinza_frame.findChild(QLabel, "step_value")
        self._pinza_desc = pinza_frame.findChild(QLabel, "step_desc")
        steps_layout.addWidget(pinza_frame)

        main_layout.addLayout(steps_layout)

        self._sensor_label = QLabel("Sensor: —")
        self._sensor_label.setProperty("role", "muted")
        self._sensor_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self._sensor_label)

    def _make_step_frame(self, title: str) -> QFrame:
        frame = QFrame()
        frame.setProperty("role", "card")
        layout = QVBoxLayout(frame)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(4)
        layout.setContentsMargins(16, 12, 16, 12)

        title_label = QLabel(title)
        title_label.setProperty("role", "section")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        step_value = QLabel("0")
        step_value.setObjectName("step_value")
        step_value.setProperty("role", "value")
        step_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(step_value)

        step_desc = QLabel("—")
        step_desc.setObjectName("step_desc")
        step_desc.setProperty("role", "muted")
        step_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        step_desc.setWordWrap(True)
        layout.addWidget(step_desc)

        return frame

    def update_state(self, paso_alambre: int, paso_pinza: int, sensor_esperado: str = "") -> None:
        self._alambre_step.setText(str(paso_alambre))
        self._alambre_desc.setText(self.ALAMBRE_DESCRIPTIONS.get(paso_alambre, "—"))

        self._pinza_step.setText(str(paso_pinza))
        self._pinza_desc.setText(self.PINZA_DESCRIPTIONS.get(paso_pinza, "—"))

        if sensor_esperado:
            self._sensor_label.setText(f"Sensor: {sensor_esperado}")

        if paso_alambre == 0 and paso_pinza == 0:
            status, role = "ESPERANDO", "muted"
        elif paso_alambre > 0 or paso_pinza > 0:
            status, role = "CICLO ACTIVO", "success"
        else:
            status, role = "EN PROGRESO", "warning"

        self._status_label.setText(status)
        set_property(self._status_label, "role", role)
