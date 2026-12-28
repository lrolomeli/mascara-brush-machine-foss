"""Tablero principal: estado de la maquina, paso a paso y accesos rapidos.

Muestra el estado de la secuencia para el operador, los controles de paso a
paso y un menu de accesos rapidos al resto de pantallas.
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.machine import SubroutineDef
from hmi.logic.view_models import MachineMode, StepsState
from hmi.ui.widgets import IndustrialButton, SectionFrame, ServoPositionDisplay


class DashboardView(QWidget):
    """Tablero principal con estado, paso a paso y accesos rapidos."""

    step_next = Signal()
    step_jump = Signal(int, int)
    reset_sequence = Signal()
    debug_mode_changed = Signal(bool)
    view_requested = Signal(str)

    QUICK_ACCESS = (
        ("sensors", "Sensores"),
        ("outputs", "Válvulas"),
        ("servo", "Servo"),
        ("diagnostics", "Diagnóstico"),
        ("settings", "Configuración"),
    )

    DEBUG_HOLD_SECONDS = 0.5

    def __init__(self, subroutines: list[SubroutineDef] | None = None,
                 parent=None):
        super().__init__(parent)
        self._subroutines = list(subroutines or [])
        self._steps = StepsState()
        self._mode = MachineMode()
        self._active_sub = 0
        self._debug_hold_until = 0.0
        self._build_ui()
        self.apply_mode(self._mode)

    # ------------------------------------------------------------------
    # Construccion de UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(0, 0, 0, 0)

        root.addWidget(self._build_status_frame())
        root.addWidget(self._build_quick_access_frame())
        root.addWidget(self._build_subroutine_frame())
        root.addWidget(self._build_debug_frame())
        self._pin_warning = QLabel(
            "Aviso: el PIN de operario sigue siendo el de fábrica (0000). "
            "Cámbialo con .venv/bin/python -m hmi.api --set-pin")
        self._pin_warning.setProperty("role", "banner")
        self._pin_warning.setWordWrap(True)
        self._pin_warning.hide()
        root.addWidget(self._pin_warning)
        root.addStretch()

    def _build_quick_access_frame(self) -> SectionFrame:
        frame = SectionFrame("Accesos rápidos")
        grid = QGridLayout()
        grid.setSpacing(12)
        self._quick_buttons: dict[str, IndustrialButton] = {}
        self._quick_titles: dict[str, str] = {}
        for idx, (key, title) in enumerate(self.QUICK_ACCESS):
            btn = IndustrialButton(title, "neutral", 220, 68)
            btn.clicked.connect(
                lambda _checked=False, k=key: self.view_requested.emit(k))
            self._quick_buttons[key] = btn
            self._quick_titles[key] = title
            grid.addWidget(btn, idx // 3, idx % 3)
        for col in range(3):
            grid.setColumnStretch(col, 1)
        frame.content_layout.addLayout(grid)
        return frame

    def set_quick_summary(self, key: str, summary: str = "") -> None:
        """Actualiza el texto resumido de una tarjeta de acceso rapido."""
        btn = self._quick_buttons.get(key)
        if btn is None:
            return
        title = self._quick_titles[key]
        texto = f"{title}\n{summary}" if summary else title
        if btn.text() != texto:
            btn.setText(texto)

    def set_default_pin_warning(self, visible: bool) -> None:
        """Muestra aviso si sigue activo el PIN de fabrica."""
        self._pin_warning.setVisible(bool(visible))

    def _build_status_frame(self) -> SectionFrame:
        frame = SectionFrame("Qué está haciendo la máquina")
        layout = frame.content_layout
        layout.setSpacing(8)

        self._state_label = QLabel("LISTO PARA INICIAR")
        self._state_label.setProperty("role", "itemTitle")
        layout.addWidget(self._state_label)

        row = QHBoxLayout()
        row.setSpacing(16)
        self._step_label = QLabel("Paso 0 · Reposo (reset)")
        self._step_label.setProperty("role", "valueSmall")
        row.addWidget(self._step_label)
        self._next_label = self._label("Siguiente: —")
        row.addWidget(self._next_label, stretch=1)
        layout.addLayout(row)

        self._hint_label = self._label("")
        self._hint_label.setWordWrap(True)
        layout.addWidget(self._hint_label)
        return frame

    def _build_subroutine_frame(self) -> SectionFrame:
        frame = SectionFrame("Subrutina activa")
        row = QHBoxLayout()
        row.setSpacing(16)
        self._displays: dict[int, ServoPositionDisplay] = {}
        for sub in self._subroutines:
            if sub.pending:
                continue
            display = ServoPositionDisplay(sub.label)
            row.addWidget(display, 1)
            self._displays[sub.id] = display
        if not self._displays:
            row.addWidget(self._label("Sin subrutinas activas"))
            row.addStretch()
        elif any(sub.pending for sub in self._subroutines):
            row.addWidget(self._label("Otras subrutinas: no disponibles todavía."), 1)
        frame.content_layout.addLayout(row)
        return frame

    def _build_debug_frame(self) -> SectionFrame:
        frame = SectionFrame("Avanzar paso a paso")
        layout = frame.content_layout
        layout.setSpacing(10)

        self._chk_debug = QCheckBox("Activar paso a paso (los sensores no actúan)")
        self._chk_debug.toggled.connect(self._on_debug_toggled)
        layout.addWidget(self._chk_debug)

        self._debug_hint = self._label("")
        self._debug_hint.setWordWrap(True)
        layout.addWidget(self._debug_hint)

        self._debug_controls = QWidget()
        self._make_transparent(self._debug_controls)
        controls_layout = QVBoxLayout(self._debug_controls)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(10)
        controls_layout.addWidget(self._build_jump_row())
        controls_layout.addWidget(self._build_actions())
        self._debug_controls.hide()
        layout.addWidget(self._debug_controls)
        return frame

    def _build_jump_row(self) -> QWidget:
        container = QWidget()
        self._make_transparent(container)
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)

        row.addWidget(self._label("Subrutina"))
        self._sub_combo = QComboBox()
        self._sub_combo.setMinimumHeight(44)
        for sub in self._subroutines:
            if sub.pending:
                continue
            self._sub_combo.addItem(sub.label, sub.id)
        self._sub_combo.currentIndexChanged.connect(self._refresh_steps)
        row.addWidget(self._sub_combo)

        row.addWidget(self._label("Paso"))
        self._step_combo = QComboBox()
        self._step_combo.setMinimumHeight(44)
        row.addWidget(self._step_combo, 1)

        self._btn_jump = IndustrialButton("IR AL PASO", "neutral", 160, 56)
        self._btn_jump.clicked.connect(self._on_jump)
        row.addWidget(self._btn_jump)

        self._refresh_steps()
        return container

    def _build_actions(self) -> QWidget:
        container = QWidget()
        self._make_transparent(container)
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        self._btn_prev = IndustrialButton("PASO ANTERIOR", "neutral", 220, 64)
        self._btn_prev.clicked.connect(self._on_prev)
        row.addWidget(self._btn_prev)

        self._btn_next = IndustrialButton("SIGUIENTE PASO", "primary", 240, 72)
        self._btn_next.clicked.connect(self.step_next.emit)
        row.addWidget(self._btn_next)

        self._btn_reset = IndustrialButton("REINICIAR SECUENCIA", "reset", 220, 64)
        self._btn_reset.clicked.connect(self.reset_sequence.emit)
        row.addWidget(self._btn_reset)
        row.addStretch()
        return container

    @staticmethod
    def _make_transparent(widget: QWidget) -> None:
        widget.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground, True)
        widget.setAutoFillBackground(False)

    def _label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        return lbl

    # ------------------------------------------------------------------
    # Comportamiento
    # ------------------------------------------------------------------
    def _refresh_steps(self) -> None:
        self._step_combo.clear()
        sub = self._subroutine(self._sub_combo.currentData())
        if sub is None:
            self._btn_jump.setEnabled(False)
            return
        for step in sub.steps:
            self._step_combo.addItem(
                f"{step.value} — {step.label}", step.value)
        self._btn_jump.setEnabled(self._debug_controls.isVisible())

    def _subroutine(self, sub_id: int | None) -> SubroutineDef | None:
        for sub in self._subroutines:
            if sub.id == sub_id:
                return sub
        return None

    def _on_debug_toggled(self, checked: bool) -> None:
        self._debug_hold_until = (
            time.monotonic() + self.DEBUG_HOLD_SECONDS)
        controls_on = checked and not self._mode.is_manual
        self._debug_controls.setVisible(controls_on)
        self._set_step_controls_enabled(controls_on)
        self._update_status()
        self.debug_mode_changed.emit(checked)

    def _on_jump(self) -> None:
        sub = self._sub_combo.currentData()
        step = self._step_combo.currentData()
        if sub is None or step is None:
            return
        self.step_jump.emit(int(sub), int(step))

    def _on_prev(self) -> None:
        sub = self._active_sub or self._sub_combo.currentData()
        if not sub:
            return
        actual = self._step_value(int(sub))
        anterior = self._previous_target(int(sub), actual)
        if anterior is not None:
            self.step_jump.emit(*anterior)

    def _step_value(self, sub_id: int) -> int:
        return {
            1: self._steps.wire,
            2: self._steps.grip,
            3: self._steps.sub3,
        }.get(sub_id, 0)

    def _previous_target(self, sub_id: int,
                         step: int) -> tuple[int, int] | None:
        plano = [(sub.id, item.value)
                 for sub in self._subroutines
                 if not sub.pending
                 for item in sub.steps]
        try:
            indice = plano.index((sub_id, step))
        except ValueError:
            return None
        return plano[indice - 1] if indice > 0 else None

    def _set_step_controls_enabled(self, enabled: bool) -> None:
        for widget in (self._btn_prev, self._btn_next, self._btn_reset):
            widget.setEnabled(enabled)
        self._btn_jump.setEnabled(
            enabled and self._step_combo.count() > 0)

    def apply_mode(self, mode: MachineMode) -> None:
        """Refresca el modo y habilita la depuracion solo en AUTO + RESET."""
        self._mode = mode
        hold = time.monotonic() < self._debug_hold_until
        if not hold:
            if self._chk_debug.isChecked() != mode.step_mode:
                blocked = self._chk_debug.blockSignals(True)
                self._chk_debug.setChecked(mode.step_mode)
                self._chk_debug.blockSignals(blocked)

        puede_depurar = (
            not mode.is_manual and mode.in_reset and not mode.continuous)
        self._chk_debug.setEnabled(puede_depurar)

        if mode.is_manual:
            hint = ("El paso a paso solo funciona en AUTOMÁTICO. "
                    "Sal del modo manual desde la pestaña Válvulas.")
        elif mode.continuous:
            hint = "Desactiva CONTINUO para usar el paso a paso."
        elif not mode.in_reset:
            hint = "Pulsa RESET para poder activar o desactivar el paso a paso."
        elif self._chk_debug.isChecked():
            hint = ("Pulsa SIGUIENTE PASO para hacer una acción. "
                    "Los sensores no bloquean.")
        else:
            hint = "Marca la casilla para avanzar tú mismo, acción a acción."
        self._debug_hint.setText(hint)

        controls_on = self._chk_debug.isChecked() and not mode.is_manual
        self._debug_controls.setVisible(controls_on)
        self._set_step_controls_enabled(controls_on)
        self._update_status()

    # ------------------------------------------------------------------
    # Render (llamado por el presentador / controladores)
    # ------------------------------------------------------------------
    def render(self, steps: StepsState) -> None:
        self._steps = steps
        valores = {1: steps.wire, 2: steps.grip, 3: steps.sub3}
        for sub_id, display in self._displays.items():
            sub = self._subroutine(sub_id)
            if sub is not None and sub.pending:
                display.set_value("—")
            else:
                display.set_value(valores.get(sub_id, 0))
        sub = self._subroutine(steps.sub_id)
        self._active_sub = steps.sub_id if sub and not sub.pending else 0
        self._update_status()

    def _sub1_step_text(self, value: int) -> str:
        sub = self._subroutine(1)
        if value == 0:
            return "Paso 0 · Reposo (reset)"
        if sub is not None:
            for item in sub.steps:
                if item.value == value:
                    return f"Paso {value} · {item.label}"
        return f"Paso {value}"

    def _sub1_next_text(self, value: int) -> str:
        sub = self._subroutine(1)
        if sub is None:
            return "Siguiente: —"
        pasos = list(sub.steps)
        if value in (0, 100):
            objetivo = sub.steps[1] if len(sub.steps) > 1 else sub.steps[0]
            return f"Siguiente: {objetivo.value} · {objetivo.label}"
        for idx, item in enumerate(pasos):
            if item.value == value:
                if idx + 1 < len(pasos):
                    nxt = pasos[idx + 1]
                else:
                    nxt = pasos[0]
                return f"Siguiente: {nxt.value} · {nxt.label}"
        return "Siguiente: —"

    def _update_status(self) -> None:
        mode = self._mode
        value = self._steps.wire
        self._step_label.setText(self._sub1_step_text(value))
        self._next_label.setText(self._sub1_next_text(value))

        if mode.is_manual:
            self._state_label.setText("MODO MANUAL · Secuencia detenida")
            self._hint_label.setText(
                "Las válvulas se manejan en la pestaña Válvulas. "
                "Para volver a producir, sal del modo manual en Válvulas.")
        elif mode.step_mode:
            self._state_label.setText("PASO A PASO · Avanza con el botón")
            self._hint_label.setText(
                "Pulsa SIGUIENTE PASO para hacer una acción. "
                "Los sensores no bloquean.")
        elif mode.in_reset or value == 0:
            self._state_label.setText("LISTO PARA INICIAR")
            self._hint_label.setText(
                "Pulsa INICIO en el panel derecho para que la máquina haga el ciclo.")
        elif value == 100:
            self._state_label.setText("FIN DE SECUENCIA")
            self._hint_label.setText(
                "La secuencia terminó. Pulsa INICIO para otra pieza "
                "o RESET para cambiar de modo.")
        else:
            self._state_label.setText("EN MARCHA · La máquina avanza sola")
            self._hint_label.setText(
                "No hace falta tocar nada: avanzará al activarse el sensor. "
                "Si se queda parada, revisa la pestaña Sensores. "
                "Usa PARO o RESET para detener.")
