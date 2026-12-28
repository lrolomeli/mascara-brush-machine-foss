"""Vista de Valvulas: control manual con PIN y reglas antichoque.

Entrar en esta vista ya implica pasar por PIN/confirmacion y activar el modo
manual desde la navegacion; aqui solo se muestran las valvulas y su estado.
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
        self._is_manual = False
        self._authorized = False
        self._pending_mode = False
        self._default_pin = False
        self._connected = True
        self._build_ui(items)
        self._apply_state_ui()

    def _build_ui(self, items: list[tuple[str, str]]) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        self._out_frame = SectionFrame("Válvulas")
        outl = self._out_frame.content_layout

        self._notice_label = QLabel("")
        self._notice_label.setProperty("role", "banner")
        self._notice_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._notice_label.setWordWrap(True)
        outl.addWidget(self._notice_label)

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

        root.addWidget(self._out_frame)
        root.addStretch()

    # ------------------------------------------------------------------
    # Acceso y estado
    # ------------------------------------------------------------------
    def set_default_pin(self, using_default: bool) -> None:
        self._default_pin = bool(using_default)
        self._apply_state_ui()

    def set_connected(self, connected: bool) -> None:
        self._connected = bool(connected)
        self._apply_state_ui()

    def set_access(self, is_manual: bool, authorized: bool, *,
                   pending: bool = False) -> None:
        estado = (bool(is_manual), bool(authorized), bool(pending))
        if estado == (self._is_manual, self._authorized, self._pending_mode):
            self._apply_state_ui()
            return
        self._is_manual, self._authorized, self._pending_mode = estado
        self._pending.clear()
        self._apply_state_ui()

    def set_mode(self, is_manual: bool) -> None:
        self.set_access(is_manual, self._authorized if is_manual else False)

    def _puede_forzar(self) -> bool:
        return (self._connected and self._is_manual and self._authorized
                and not self._pending_mode)

    def _apply_state_ui(self) -> None:
        editable = self._puede_forzar()
        if not self._connected:
            notice = "PLC sin conexión · solo consulta"
        elif self._pending_mode:
            notice = "Activando control manual…"
        elif not self._is_manual:
            notice = ""
        elif not self._authorized:
            notice = "Introduce el PIN de operario para usar las válvulas."
        else:
            notice = ""
        self._notice_label.setText(notice)
        self._notice_label.setVisible(bool(notice))

        if self._default_pin:
            self._hint_label.setText(
                "Aviso: el PIN de operario es el de fábrica (0000). "
                "Cámbialo con .venv/bin/python -m hmi.api --set-pin")
        else:
            self._hint_label.setText(
                "Comprueba que la zona está libre antes de activar una "
                "válvula. Si algo no va bien, pulsa APAGAR TODO.")

        self._set_toggles_enabled(editable)
        self._btn_clear.setEnabled(editable)
        if editable:
            self._apply_interlocks()
        else:
            for vt in self._toggle_widgets.values():
                vt.set_blocked(False, "")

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
        elif not self._puede_forzar():
            widget.set_state(False)
            return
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
