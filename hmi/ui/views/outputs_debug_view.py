"""Vista de Valvulas (Modo Manual).

Solo presentacion: recibe descriptores y estado del presentador. Emite la
intencion `output_command(tag, state)` al router de comandos.

El modo manual es de operario autorizado (PIN). Ademas las reglas
antichoque declaradas en el modelo bloquean las combinaciones incompatibles;
aqui se avisan y se deshabilitan, y ``MachineService``/PLC las respaldan.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.machine import MachineModel
from hmi.logic.safety import output_block_reason
from hmi.logic.view_models import OutputItem
from hmi.ui.widgets import IndustrialButton, SectionFrame, ValveToggle

COLS = 5


class OutputsDebugView(QWidget):
    """Vista de valvulas con forzado manual protegido."""

    output_command = Signal(str, bool)
    clear_outputs_requested = Signal()

    PENDING_TIMEOUT_SECONDS = 1.5

    def __init__(self, items: list[tuple[str, str]], parent=None, *,
                 model: MachineModel | None = None,
                 confirm: Callable[[str, str], bool] | None = None):
        super().__init__(parent)
        self._model = model
        self._confirm = confirm or self._confirm_dialog
        self._toggle_widgets: dict[str, ValveToggle] = {}
        self._labels: dict[str, str] = dict(items)
        self._items: dict[str, OutputItem] = {
            tag: OutputItem(tag=tag, label=label) for tag, label in items}
        self._pending: dict[str, tuple[bool, float]] = {}
        self._is_manual = True
        self._authorized = True
        self._build_ui(items)

    def _build_ui(self, items: list[tuple[str, str]]) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        self._warning_label = QLabel("")
        self._warning_label.setProperty("role", "banner")
        self._warning_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._warning_label.setWordWrap(True)
        root.addWidget(self._warning_label)

        out_frame = SectionFrame("Válvulas")
        outl = out_frame.content_layout

        self._btn_clear = IndustrialButton("APAGAR TODO", "stop", 260, 64)
        self._btn_clear.clicked.connect(self._on_clear)
        outl.addWidget(self._btn_clear, alignment=Qt.AlignmentFlag.AlignHCenter)

        grid = QGridLayout()
        grid.setSpacing(12)
        for idx, (tag, label) in enumerate(items):
            vt = ValveToggle(idx + 1)
            vt.set_label_text(label)
            vt.setToolTip(f"Salida {tag}")
            vt.toggled_signal.connect(
                lambda _index, state, tag=tag: self._on_toggled(tag, state))
            self._toggle_widgets[tag] = vt
            grid.addWidget(vt, idx // COLS, idx % COLS)
        outl.addLayout(grid)

        self._hint_label = QLabel(
            "Comprueba que la zona está libre antes de activar una válvula. "
            "Si algo no va bien, pulsa APAGAR TODO.")
        self._hint_label.setProperty("role", "muted")
        self._hint_label.setWordWrap(True)
        self._hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outl.addWidget(self._hint_label)

        root.addWidget(out_frame)
        root.addStretch()
        self._update_access_ui()

    # ------------------------------------------------------------------
    # Acceso y modo
    # ------------------------------------------------------------------
    def set_access(self, is_manual: bool, authorized: bool) -> None:
        """Habilita las válvulas solo en MANUAL y con PIN introducido."""
        if (is_manual, authorized) == (self._is_manual, self._authorized):
            return
        self._is_manual = is_manual
        self._authorized = authorized
        self._pending.clear()
        self._update_access_ui()

    def set_mode(self, is_manual: bool) -> None:
        self.set_access(is_manual, self._authorized if is_manual else False)

    def _puede_forzar(self) -> bool:
        return self._is_manual and self._authorized

    def _update_access_ui(self) -> None:
        if not self._is_manual:
            texto = "Cambia a modo MANUAL (con PIN de operario) para activar válvulas."
            activo = False
        elif not self._authorized:
            texto = "Modo MANUAL bloqueado. Pulsa MANUAL e introduce el PIN de operario."
            activo = False
        else:
            texto = ""
            activo = True
        self._warning_label.setText(texto)
        self._warning_label.setVisible(bool(texto))
        self._set_toggles_enabled(activo)
        self._btn_clear.setEnabled(activo)
        if activo:
            self._apply_interlocks()

    def _set_toggles_enabled(self, enabled: bool) -> None:
        for vt in self._toggle_widgets.values():
            vt.set_enabled(enabled)

    # ------------------------------------------------------------------
    # Interlaves declarados
    # ------------------------------------------------------------------
    def _effective_items(self) -> list[OutputItem]:
        items: list[OutputItem] = []
        for tag, item in self._items.items():
            pending = self._pending.get(tag)
            if pending is not None:
                items.append(replace(item, on=pending[0]))
            else:
                items.append(item)
        return items

    def _apply_interlocks(self) -> None:
        items = self._effective_items()
        for tag, vt in self._toggle_widgets.items():
            motivo = None
            if self._model is not None and self._puede_forzar():
                motivo = output_block_reason(self._model, items, tag)
            vt.set_blocked(bool(motivo), motivo or "")

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def _on_toggled(self, tag: str, state: bool) -> None:
        widget = self._toggle_widgets[tag]
        if state:
            if not self._puede_forzar():
                widget.set_state(False)
                return
            if self._model is not None:
                motivo = output_block_reason(
                    self._model, self._effective_items(), tag)
                if motivo:
                    widget.set_state(False)
                    self._apply_interlocks()
                    return
            etiqueta = self._labels.get(tag, tag)
            if not self._confirm(tag, etiqueta):
                widget.set_state(False)
                return
        # Mantener el estado pedido hasta que el PLC lo confirme; evita el
        # rebote visual cuando el eco llega en el siguiente ciclo de lectura.
        self._pending[tag] = (
            state, time.monotonic() + self.PENDING_TIMEOUT_SECONDS)
        self.output_command.emit(tag, state)

    def _on_clear(self) -> None:
        if not self._puede_forzar():
            return
        deadline = time.monotonic() + self.PENDING_TIMEOUT_SECONDS
        self._pending = {
            tag: (False, deadline) for tag in self._toggle_widgets}
        for widget in self._toggle_widgets.values():
            widget.set_state(False)
        self.clear_outputs_requested.emit()

    def _confirm_dialog(self, _tag: str, label: str) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Activar válvula")
        box.setText(f"¿Activar {label}?")
        box.setInformativeText(
            "La válvula se moverá inmediatamente. Comprueba que la zona está libre.")
        btn_si = box.addButton("ACTIVAR", QMessageBox.ButtonRole.AcceptRole)
        btn_no = box.addButton("CANCELAR", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_no)
        box.exec()
        return box.clickedButton() is btn_si

    # ------------------------------------------------------------------
    # Render
    # ------------------------------------------------------------------
    def render(self, items: list[OutputItem]) -> None:
        now = time.monotonic()
        for item in items:
            self._items[item.tag] = item
            self._labels[item.tag] = item.label
            widget = self._toggle_widgets.get(item.tag)
            if widget is None:
                continue
            pending = self._pending.get(item.tag)
            if pending is not None:
                expected, deadline = pending
                if item.on == expected or now >= deadline:
                    del self._pending[item.tag]
                    widget.set_state(item.on)
                else:
                    widget.set_state(expected)
            else:
                widget.set_state(item.on)
            widget.set_actual(item.actual)
        self._apply_interlocks()
