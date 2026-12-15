"""Vista de Depuracion por Pasos.

Muestra el paso actual de cada subrutina y permite avanzar, retroceder o
saltar a un paso concreto. Los saltos solo se habilitan en AUTOMATICO con
PASO A PASO y sin CONTINUO; en PASO A PASO no espera sensores.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.machine import SubroutineDef
from hmi.logic.view_models import StepsState
from hmi.ui.widgets import IndustrialButton, SectionFrame, ServoPositionDisplay


class ManualView(QWidget):
    """Vista de depuracion paso a paso."""

    step_next = Signal()
    step_jump = Signal(int, int)
    reset_sequence = Signal()

    def __init__(self, subroutines: list[SubroutineDef] | None = None,
                 parent=None):
        super().__init__(parent)
        self._subroutines = list(subroutines or [])
        self._steps = StepsState()
        self._active_sub = 0
        self._enabled = False
        self._build_ui()

    # ------------------------------------------------------------------
    # Construccion de UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        root.addWidget(self._build_subroutine_frame())
        root.addWidget(self._build_jump_frame())
        root.addLayout(self._build_actions())
        root.addWidget(self._label(
            "Disponible en AUTOMATICO con PASO A PASO y sin CONTINUO. "
            "En PASO A PASO avanza sin esperar sensores."))
        root.addStretch()
        self.set_enabled(False)

    def _build_subroutine_frame(self) -> SectionFrame:
        frame = SectionFrame("Subrutinas")
        row = QHBoxLayout()
        row.setSpacing(16)
        self._displays: dict[int, ServoPositionDisplay] = {}
        for sub in self._subroutines:
            display = ServoPositionDisplay(sub.label)
            row.addWidget(display, 1)
            self._displays[sub.id] = display
        if not self._subroutines:
            row.addWidget(self._label("Sin subrutinas configuradas"))
            row.addStretch()
        frame.content_layout.addLayout(row)

        self._active_label = self._label("Subrutina activa: —")
        frame.content_layout.addWidget(self._active_label)
        return frame

    def _build_jump_frame(self) -> SectionFrame:
        frame = SectionFrame("Ir a paso")
        row = QHBoxLayout()
        row.setSpacing(12)

        row.addWidget(self._label("Subrutina"))
        self._sub_combo = QComboBox()
        self._sub_combo.setMinimumHeight(44)
        for sub in self._subroutines:
            self._sub_combo.addItem(sub.label, sub.id)
        self._sub_combo.currentIndexChanged.connect(self._refresh_steps)
        row.addWidget(self._sub_combo)

        row.addWidget(self._label("Paso"))
        self._step_combo = QComboBox()
        self._step_combo.setMinimumHeight(44)
        row.addWidget(self._step_combo, 1)

        self._btn_jump = IndustrialButton("IR A PASO", "neutral", 160, 56)
        self._btn_jump.clicked.connect(self._on_jump)
        row.addWidget(self._btn_jump)

        frame.content_layout.addLayout(row)
        self._refresh_steps()
        return frame

    def _build_actions(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(16)

        self._btn_prev = IndustrialButton("PASO ATRAS", "neutral", 220, 72)
        self._btn_prev.clicked.connect(self._on_prev)
        row.addWidget(self._btn_prev)

        self._btn_next = IndustrialButton("PASO SIGUIENTE", "primary", 240, 96)
        self._btn_next.clicked.connect(self.step_next.emit)
        row.addWidget(self._btn_next)

        self._btn_reset = IndustrialButton("RESET SECUENCIA", "reset", 220, 72)
        self._btn_reset.clicked.connect(self.reset_sequence.emit)
        row.addWidget(self._btn_reset)
        row.addStretch()
        return row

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
        self._btn_jump.setEnabled(self._enabled)

    def _subroutine(self, sub_id: int | None) -> SubroutineDef | None:
        for sub in self._subroutines:
            if sub.id == sub_id:
                return sub
        return None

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
                 for item in sub.steps]
        try:
            indice = plano.index((sub_id, step))
        except ValueError:
            return None
        return plano[indice - 1] if indice > 0 else None

    def set_enabled(self, enabled: bool) -> None:
        """Habilita los controles de salto segun el modo de la maquina.

        Los selectores siguen activos para poder consultar el catalogo; solo
        se bloquean las acciones que mueven la secuencia.
        """
        self._enabled = enabled
        for widget in (self._btn_prev, self._btn_next, self._btn_reset):
            widget.setEnabled(enabled)
        self._btn_jump.setEnabled(
            enabled and self._step_combo.count() > 0)

    # ------------------------------------------------------------------
    # Render (llamado por el presentador / controladores)
    # ------------------------------------------------------------------
    def render(self, steps: StepsState) -> None:
        self._steps = steps
        valores = {1: steps.wire, 2: steps.grip, 3: steps.sub3}
        for sub_id, display in self._displays.items():
            display.set_value(valores.get(sub_id, 0))

        if steps.sub_id in self._displays:
            self._active_sub = steps.sub_id
            sub = self._subroutine(steps.sub_id)
            paso = valores.get(steps.sub_id, 0)
            self._active_label.setText(
                f"Subrutina activa: {sub.label} — paso {paso}")
        else:
            self._active_sub = 0
            if any(valores.get(sub.id, 0) for sub in self._subroutines):
                self._active_label.setText("Subrutina activa: produccion")
            else:
                self._active_label.setText("Subrutina activa: —")
