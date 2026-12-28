"""Vista de Depuracion: ejecuta mini-rutinas completas paso a paso."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.machine import MiniRoutineDef, SubroutineDef
from hmi.logic.view_models import MachineMode, StepsState
from hmi.ui.widgets import IndustrialButton, SectionFrame


class DebugView(QWidget):
    """Paso a paso por mini-rutinas, con adelante, atras e ir al paso."""

    step_next = Signal()
    step_jump = Signal(int, int)

    def __init__(self, mini_routines: list[MiniRoutineDef] | None = None,
                 subroutines: list[SubroutineDef] | None = None,
                 parent=None):
        super().__init__(parent)
        self._routines = [mr for mr in (mini_routines or []) if mr.sub_id == 1]
        self._subroutines = list(subroutines or [])
        self._steps = StepsState()
        self._mode = MachineMode(is_manual=False, step_mode=True)
        self._pending = False
        self._connected = True
        self._waiting_mr_id: str | None = None
        self._last_value: int | None = None
        self._build_ui()
        self.apply_mode(self._mode)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        frame = SectionFrame("Depuración")
        layout = frame.content_layout
        layout.setSpacing(10)

        self._routine_label = QLabel("MR1 · Doblado del alambre")
        self._routine_label.setProperty("role", "itemTitle")
        self._routine_label.setWordWrap(True)
        layout.addWidget(self._routine_label)

        self._step_label = QLabel("Paso 0 · Reposo (reset)")
        self._step_label.setProperty("role", "muted")
        self._step_label.setWordWrap(True)
        layout.addWidget(self._step_label)

        self._hint_label = QLabel("")
        self._hint_label.setProperty("role", "muted")
        self._hint_label.setWordWrap(True)
        layout.addWidget(self._hint_label)

        actions = QHBoxLayout()
        actions.setSpacing(24)
        self._btn_prev = IndustrialButton("PASO ATRÁS", "neutral", 240, 64)
        self._btn_prev.clicked.connect(self._on_prev)
        actions.addWidget(self._btn_prev)

        self._btn_next = IndustrialButton(
            "PASO ADELANTE", "primary", 300, 80)
        self._btn_next.clicked.connect(self._on_next)
        actions.addWidget(self._btn_next)
        layout.addLayout(actions)

        jump = QHBoxLayout()
        jump.setSpacing(12)
        lbl = QLabel("Ir a:")
        lbl.setProperty("role", "muted")
        jump.addWidget(lbl)
        self._combo = QComboBox()
        self._combo.setMinimumHeight(44)
        for mr in self._routines:
            self._combo.addItem(
                f"{mr.id} · {mr.label}", self._combo_key(mr))
        self._combo.setMinimumWidth(360)
        jump.addWidget(self._combo, 1)
        self._btn_jump = IndustrialButton("IR AL PASO", "neutral", 160, 56)
        self._btn_jump.clicked.connect(self._on_jump)
        jump.addWidget(self._btn_jump)
        layout.addLayout(jump)

        root.addWidget(frame)
        root.addStretch()

    @staticmethod
    def _combo_key(mr: MiniRoutineDef) -> str:
        return f"{mr.sub_id}:{mr.entry}"

    # ------------------------------------------------------------------
    def apply_mode(self, mode: MachineMode, *, pending: bool = False,
                   connected: bool = True) -> None:
        self._mode = mode
        self._pending = pending
        self._connected = bool(connected)
        self._update()

    def render(self, steps: StepsState) -> None:
        if self._last_value is not None and steps.wire != self._last_value:
            self._waiting_mr_id = None
        self._last_value = steps.wire
        self._steps = steps
        self._update()

    def _step_name(self, value: int) -> str:
        if value == 0:
            return "Paso 0 · Reposo (reset)"
        for sub in self._subroutines:
            if sub.id != 1:
                continue
            for step in sub.steps:
                if step.value == value:
                    return f"Paso {value} · {step.label}"
        return f"Paso {value}"

    def _routine_for(self, value: int) -> MiniRoutineDef | None:
        if value == 0 and self._routines:
            return self._routines[0]
        for mr in self._routines:
            if value in mr.steps:
                return mr
        return None

    @staticmethod
    def _is_boundary(value: int) -> bool:
        # 100/130/140/150 son inicios de mini-rutina; 0 es el reset.
        return value in (0, 100, 130, 140, 150)

    def _update(self) -> None:
        value = self._steps.wire
        routine = self._routine_for(value)
        if routine is not None:
            self._routine_label.setText(f"{routine.id} · {routine.label}")
            key = self._combo_key(routine)
            if self._combo.currentData() != key:
                idx = self._combo.findData(key)
                if idx >= 0:
                    self._combo.setCurrentIndex(idx)
        else:
            self._routine_label.setText("Secuencia")
        self._step_label.setText(self._step_name(value))

        listo = (self._connected and not self._pending
                 and not self._mode.is_manual and self._mode.step_mode)
        boundary = self._is_boundary(value)
        esperando = self._waiting_mr_id is not None and boundary
        listo = listo and not esperando
        if not self._connected:
            hint = "PLC sin conexión · solo consulta."
        elif self._pending:
            hint = "Preparando la depuración…"
        elif self._mode.is_manual:
            hint = "El control manual está activo; cambia de vista."
        elif not self._mode.step_mode:
            hint = "Preparando el paso a paso…"
        elif esperando:
            nombre = self._waiting_mr_id or ""
            hint = (f"Ejecutando {nombre}… espera la confirmación del sensor.")
        elif not boundary:
            hint = "Ejecutando la mini-rutina; espera a que termine."
        else:
            hint = ("PASO ADELANTE ejecuta la mini-rutina completa. "
                    "PASO ATRÁS vuelve al inicio de la anterior.")
        self._hint_label.setText(hint)

        self._btn_next.setEnabled(listo and boundary)
        self._btn_jump.setEnabled(
            listo and boundary and self._combo.count() > 0)

        idx = -1
        if routine is not None:
            idx = self._routines.index(routine)
        prev_ok = listo and boundary and idx > 0
        self._btn_prev.setEnabled(prev_ok)

    def _on_next(self) -> None:
        routine = self._routine_for(self._steps.wire)
        if routine is not None:
            self._waiting_mr_id = routine.id
        self.step_next.emit()
        self._update()

    def _on_prev(self) -> None:
        value = self._steps.wire
        routine = self._routine_for(value)
        if routine is None:
            return
        try:
            idx = self._routines.index(routine)
        except ValueError:
            return
        if idx <= 0:
            return
        target = self._routines[idx - 1]
        self.step_jump.emit(target.sub_id, target.entry)

    def _on_jump(self) -> None:
        data = self._combo.currentData()
        if not data or ":" not in str(data):
            return
        sub_id, entry = str(data).split(":", 1)
        self.step_jump.emit(int(sub_id), int(entry))
