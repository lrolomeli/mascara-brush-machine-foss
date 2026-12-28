"""Vista de Configuracion.

Perfil de PLC, IP/puerto y guardado/reconexion.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from hmi.app_config import CONFIG_DIR
from hmi.ui.theme import set_property
from hmi.ui.widgets import IndustrialButton, SectionFrame, StatusLED

PROFILES_DIR = CONFIG_DIR / "plc_profiles"


class SettingsView(QWidget):
    """Vista de configuracion de PLC y red."""

    profile_changed = Signal(str)
    save_connection = Signal(str, int)

    def __init__(self, ip: str = "192.168.0.252", port: int = 502,
                 active_profile: str = "generic_kinco", parent=None):
        super().__init__(parent)
        self._ip_default = ip
        self._port_default = port
        self._active_profile = active_profile
        self._profiles: dict[str, str] = {}
        self._stems: dict[str, str] = {}
        self._build_ui()
        self._discover_profiles()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(16)
        root.setContentsMargins(0, 0, 0, 0)

        plc_frame = SectionFrame("Perfil de PLC")
        pl = plc_frame.content_layout

        profile_row = QHBoxLayout()
        profile_row.setSpacing(12)
        prof_lbl = QLabel("Perfil")
        prof_lbl.setProperty("role", "muted")
        profile_row.addWidget(prof_lbl)
        self._profile_combo = QComboBox()
        self._profile_combo.setMinimumWidth(300)
        self._profile_combo.setMinimumHeight(44)
        self._profile_combo.currentIndexChanged.connect(self._on_profile_changed)
        profile_row.addWidget(self._profile_combo, stretch=1)
        pl.addLayout(profile_row)

        self._profile_desc = QLabel("")
        self._profile_desc.setProperty("role", "muted")
        self._profile_desc.setWordWrap(True)
        pl.addWidget(self._profile_desc)

        note = QLabel(
            "El perfil y la IP se guardan en la configuracion local de la "
            "maquina (app_config.local.json) si existe. "
            "El valor de fabrica es generic_kinco."
        )
        note.setProperty("role", "muted")
        note.setWordWrap(True)
        pl.addWidget(note)
        root.addWidget(plc_frame)

        net_frame = SectionFrame("Red PLC")
        nl = net_frame.content_layout

        ip_row = QHBoxLayout()
        ip_row.setSpacing(12)
        ip_lbl = QLabel("IP")
        ip_lbl.setProperty("role", "muted")
        ip_row.addWidget(ip_lbl)
        self._ip_input = QLineEdit(self._ip_default)
        self._ip_input.setMinimumHeight(44)
        ip_row.addWidget(self._ip_input, stretch=1)
        nl.addLayout(ip_row)

        port_row = QHBoxLayout()
        port_row.setSpacing(12)
        port_lbl = QLabel("Puerto")
        port_lbl.setProperty("role", "muted")
        port_row.addWidget(port_lbl)
        self._port_input = QLineEdit(str(self._port_default))
        self._port_input.setMaximumWidth(120)
        self._port_input.setMinimumHeight(44)
        port_row.addWidget(self._port_input)
        port_row.addStretch()
        nl.addLayout(port_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(16)
        self._btn_save = IndustrialButton(
            "GUARDAR Y RECONECTAR", "start", 260, 64)
        self._btn_save.clicked.connect(self._on_save)
        btn_row.addWidget(self._btn_save)

        self._led_status = StatusLED("Estado", size=18)
        btn_row.addWidget(self._led_status)
        btn_row.addStretch()
        nl.addLayout(btn_row)

        self._status_label = QLabel("Desconectado")
        self._status_label.setProperty("role", "danger")
        nl.addWidget(self._status_label)
        root.addWidget(net_frame)

        pin_frame = SectionFrame("PIN de operario")
        pin_note = QLabel(
            "Protege el modo manual en Válvulas y el acceso de mando en la web. "
            "PIN de fábrica: 0000. Para cambiarlo, ejecuta en el HMI: "
            ".venv/bin/python -m hmi.api --set-pin"
        )
        pin_note.setProperty("role", "muted")
        pin_note.setWordWrap(True)
        pin_frame.content_layout.addWidget(pin_note)
        root.addWidget(pin_frame)

        root.addStretch()

    def _discover_profiles(self) -> None:
        selected_index = -1
        if PROFILES_DIR.exists():
            for f in sorted(PROFILES_DIR.glob("*.json")):
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    continue
                name = data.get("name", f.stem)
                self._profiles[name] = str(f)
                self._stems[str(f)] = f.stem
                self._profile_combo.addItem(name)
                if f.stem == self._active_profile:
                    selected_index = self._profile_combo.count() - 1

        self._profile_combo.blockSignals(True)
        self._profile_combo.setCurrentIndex(selected_index)
        self._profile_combo.blockSignals(False)
        if selected_index >= 0:
            self._on_profile_changed(selected_index)
        else:
            self._profile_desc.setText(
                f"No se encontro el perfil '{self._active_profile}' en "
                f"{PROFILES_DIR}")

    def _on_profile_changed(self, index: int) -> None:
        if index < 0:
            self._profile_desc.setText("")
            return
        name = self._profile_combo.currentText()
        path = self._profiles.get(name)
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            data = {}
        self._profile_desc.setText(data.get("description", ""))
        self.profile_changed.emit(path)

    def _on_save(self) -> None:
        ip = self._ip_input.text().strip()
        try:
            port = int(self._port_input.text().strip())
        except ValueError:
            port = 502
        self.save_connection.emit(ip, port)

    def render(self, connected: bool) -> None:
        self._led_status.set_on(connected)
        self._status_label.setText("Conectado" if connected else "Desconectado")
        set_property(self._status_label, "role",
                     "success" if connected else "danger")

    def get_current_profile_path(self) -> str:
        name = self._profile_combo.currentText()
        return self._profiles.get(name, "")

    def get_connection_params(self) -> tuple[str, int]:
        ip = self._ip_input.text().strip() or "192.168.0.252"
        try:
            port = int(self._port_input.text().strip())
        except ValueError:
            port = 502
        return ip, port
