"""Vista de Trabajo: ciclos automaticos continuo o unico.

Solo presentacion: no conoce modos internos; emite las intenciones de ciclo y
muestra un estado breve.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from hmi.logic.machine import SubroutineDef
from hmi.logic.view_models import MachineMode, StepsState
from hmi.ui.widgets import IndustrialButton, SectionFrame


class WorkView(QWidget):
    """Pantalla de trabajo automatico."""

    continuous_requested = Signal()
    single_requested = Signal()

    def __init__(self, subroutines: list[SubroutineDef] | None = None,
                 parent=None):
        super().__init__(parent)
        self._subroutines = list(subroutines or [])
        self._steps = StepsState()
        self._mode = MachineMode(is_manual=False)
        self._pending = False
        self._connected = True
        self._build_ui()
        self.apply_mode(self._mode)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        frame = SectionFrame("Trabajo")
        layout = frame.content_layout
        layout.setSpacing(10)

        self._state_label = QLabel("LISTO PARA TRABAJAR")
        self._state_label.setProperty("role", "itemTitle")
        layout.addWidget(self._state_label)

        self._step_label = QLabel("")
        self._step_label.setProperty("role", "muted")
        self._step_label.setWordWrap(True)
        layout.addWidget(self._step_label)

        self._hint_label = QLabel("")
        self._hint_label.setProperty("role", "muted")
        self._hint_label.setWordWrap(True)
        layout.addWidget(self._hint_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(24)
        self._btn_continuous = IndustrialButton(
            "CICLO CONTINUO", "start", 320, 96)
        self._btn_continuous.clicked.connect(self.continuous_requested.emit)
        buttons.addWidget(self._btn_continuous)

        self._btn_single = IndustrialButton(
            "UN SOLO CICLO", "primary", 320, 96)
        self._btn_single.clicked.connect(self.single_requested.emit)
        buttons.addWidget(self._btn_single)
        layout.addLayout(buttons)

        root.addWidget(frame)
        root.addStretch()

    def apply_mode(self, mode: MachineMode, *, pending: bool = False,
                   connected: bool = True) -> None:
        self._mode = mode
        self._pending = pending
        self._connected = bool(connected)
        self._update()

    def render(self, steps: StepsState) -> None:
        self._steps = steps
        self._update()

    def _step_text(self, value: int) -> str:
        if value == 0:
            return "Paso 0 · Reposo (reset)"
        for sub in self._subroutines:
            if sub.id != 1:
                continue
            for step in sub.steps:
                if step.value == value:
                    return f"Paso {value} · {step.label}"
        return f"Paso {value}"

    def _update(self) -> None:
        value = self._steps.wire
        self._step_label.setText(self._step_text(value))

        if not self._connected:
            estado = "PLC SIN CONEXIÓN"
            hint = "Solo consulta. Revisa Configuración para reconectar."
            activo = False
        elif self._pending:
            estado = "PREPARANDO…"
            hint = "Esperando confirmación del PLC."
            activo = False
        elif self._mode.is_manual:
            estado = "CONTROL MANUAL ACTIVO"
            hint = "Cambia de vista desde la barra lateral."
            activo = False
        elif value in (0, 100):
            estado = "LISTO PARA TRABAJAR" if value == 0 else "CICLO TERMINADO"
            hint = "Pulsa CICLO CONTINUO o UN SOLO CICLO."
            activo = True
        else:
            estado = "TRABAJANDO"
            hint = "El ciclo avanza solo. Usa PARO o RESET para detener."
            activo = False
        self._state_label.setText(estado)
        self._hint_label.setText(hint)
        self._btn_continuous.setEnabled(activo)
        self._btn_single.setEnabled(activo)
