"""Pestana de diagnostico Modbus (solo lectura).

Usa la misma conexion del ModbusWorker. Permite leer VW/VD/Q/I por direccion,
con presets, AUTO y pausa opcional del polling normal.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from hmi.logic.diagnostics import (
    AREA_LABELS,
    PRESETS,
    DiagRequest,
    parse_tokens,
    result_from_values,
)
from hmi.ui import theme
from hmi.ui.widgets import IndustrialButton, SectionFrame


class DiagnosticsView(QWidget):
    """Lector de direcciones Modbus, sin escrituras."""

    read_requested = Signal(object)
    pause_requested = Signal(bool)

    def __init__(self, presets: dict[str, str] | None = None, parent=None):
        super().__init__(parent)
        self._presets = dict(presets or PRESETS)
        self._auto_timer = QTimer(self)
        self._auto_timer.setInterval(500)
        self._auto_timer.timeout.connect(self._request_read)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        frame = SectionFrame("Lector Modbus (solo lectura)")
        layout = frame.content_layout

        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(self._label("Area"))
        self._area_combo = QComboBox()
        for key, text in AREA_LABELS.items():
            self._area_combo.addItem(text, key)
        self._area_combo.setMinimumWidth(190)
        self._area_combo.setMinimumHeight(44)
        row.addWidget(self._area_combo)

        row.addWidget(self._label("Direcciones"))
        default_preset = self._presets.get("Alarmas")
        if default_preset is None and self._presets:
            default_preset = next(iter(self._presets.values()))
        self._addr_edit = QLineEdit(default_preset or "")
        self._addr_edit.setMinimumHeight(44)
        self._addr_edit.returnPressed.connect(self._request_read)
        row.addWidget(self._addr_edit, stretch=1)

        self._btn_read = IndustrialButton("LEER", "start", 140, 64)
        self._btn_read.clicked.connect(self._request_read)
        row.addWidget(self._btn_read)
        layout.addLayout(row)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(10)
        for name in self._presets:
            btn = IndustrialButton(name.upper(), "neutral", 150, 52)
            btn.clicked.connect(lambda _=False, n=name: self._apply_preset(n))
            preset_row.addWidget(btn)
        preset_row.addStretch()
        layout.addLayout(preset_row)

        opt_row = QHBoxLayout()
        opt_row.setSpacing(18)
        self._auto_check = QCheckBox("AUTO (500 ms)")
        self._auto_check.toggled.connect(self._on_auto)
        opt_row.addWidget(self._auto_check)

        self._pause_check = QCheckBox("PAUSAR HMI")
        self._pause_check.toggled.connect(self._on_pause)
        opt_row.addWidget(self._pause_check)

        self._status_label = self._label("Listo.")
        opt_row.addWidget(self._status_label, stretch=1)
        layout.addLayout(opt_row)

        log_row = QHBoxLayout()
        log_row.setSpacing(10)
        self._record_check = QCheckBox("REGISTRAR EN LOG")
        log_row.addWidget(self._record_check)
        self._note_edit = QLineEdit()
        self._note_edit.setPlaceholderText("Nota para el log (opcional)")
        self._note_edit.setMinimumHeight(44)
        log_row.addWidget(self._note_edit, stretch=1)
        self._btn_save = IndustrialButton("GUARDAR AHORA", "neutral", 190, 52)
        self._btn_save.clicked.connect(self._save_now)
        log_row.addWidget(self._btn_save)
        layout.addLayout(log_row)

        note = self._label(
            "M/MB no se exponen por Modbus: para %M usa KincoBuilder. "
            "PAUSAR HMI detiene el polling normal; el PLC sigue ejecutando. "
            "REGISTRAR guarda cada lectura en data/logs/diagnostics.log; "
            "GUARDAR AHORA captura la tabla con la nota actual."
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["Direccion", "Area", "Tipo", "Valor", "Hex / Bin", "Detalle"])
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self._table.setMinimumHeight(260)
        layout.addWidget(self._table)

        root.addWidget(frame)
        root.addStretch()

    def _label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setProperty("role", "muted")
        return lbl

    def _current_area(self) -> str:
        return self._area_combo.currentData() or "VW"

    def _apply_preset(self, name: str) -> None:
        self._addr_edit.setText(self._presets[name])
        if name == "E/S":
            self._area_combo.setCurrentIndex(
                self._area_combo.findData("I"))
        elif name in ("Alarmas", "Servo"):
            self._area_combo.setCurrentIndex(
                self._area_combo.findData("VW"))
        self._request_read()

    def _request_read(self, force_record: bool = False) -> None:
        try:
            requests = parse_tokens(self._addr_edit.text(), self._current_area())
        except ValueError as exc:
            self._status_label.setText(str(exc))
            return
        record = bool(force_record) or self._record_check.isChecked()
        nota = self._note_edit.text().strip()
        payload = [
            {
                "label": r.label,
                "area": r.area,
                "address": r.address,
                "count": r.count,
                "dtype": r.dtype,
                "record": record,
                "note": nota,
                "source": "qt",
            }
            for r in requests
        ]
        self._status_label.setText(f"Leyendo {len(payload)} direccion(es)...")
        self.read_requested.emit(payload)

    def _save_now(self, *_args) -> None:
        """Captura la tabla actual en el log, aunque no este en modo registrar."""
        self._request_read(force_record=True)

    def _on_auto(self, checked: bool) -> None:
        if checked:
            self._auto_timer.start()
            self._request_read()
        else:
            self._auto_timer.stop()

    def _on_pause(self, checked: bool) -> None:
        self.pause_requested.emit(checked)
        self._status_label.setText(
            "HMI PAUSADO: solo lecturas de diagnostico."
            if checked else "HMI normal: polling reactivado.")

    def render_raw(self, results: list[dict]) -> None:
        self._table.setRowCount(0)
        errors = 0
        for item in results:
            req = DiagRequest(
                label=str(item.get("label", "")),
                area=str(item.get("area", "")),
                address=int(item.get("address", 0)),
                count=int(item.get("count", 1)),
                dtype=str(item.get("dtype", "word")),
            )
            res = result_from_values(
                req, item.get("values", []), item.get("error", ""))
            if res.error:
                errors += 1
            self._add_row(res)

        if errors:
            self._status_label.setText(f"{errors} error(es) de lectura.")
        else:
            self._status_label.setText(f"OK: {len(results)} valor(es).")

    def _add_row(self, res) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)
        hex_bin = " ".join(x for x in (res.hex_text, res.bin_text) if x)
        values = [res.label, res.area, res.dtype, res.text, hex_bin, res.detail]
        for col, value in enumerate(values):
            item = QTableWidgetItem(str(value))
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if res.error:
                item.setForeground(QBrush(QColor(theme.DANGER)))
            self._table.setItem(row, col, item)
        if res.error:
            self._table.setToolTip(res.error)

    def hideEvent(self, event) -> None:
        self._auto_timer.stop()
        self._auto_check.setChecked(False)
        if self._pause_check.isChecked():
            self._pause_check.setChecked(False)
        super().hideEvent(event)
