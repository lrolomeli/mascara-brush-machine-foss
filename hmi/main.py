"""HMI Industrial - Punto de entrada.

Inicializa QApplication con tema oscuro industrial, crea el ModbusWorker
y la MainWindow. Ejecutar con: python -m hmi.main
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from hmi.ui.theme import apply_theme

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"


def load_app_config() -> dict:
    config_path = CONFIG_DIR / "app_config.json"
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "plc": {"ip": "192.168.0.252", "port": 502, "unit_id": 1},
        "polling": {"interval_ms": 100},
    }


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main() -> int:
    setup_logging()
    logger = logging.getLogger(__name__)

    config = load_app_config()
    plc_cfg = config.get("plc", {})
    poll_cfg = config.get("polling", {})

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    apply_theme(app)

    from hmi.comms.plc_adapter import ModbusTCPAdapter, PLCProfile
    from hmi.comms.modbus_worker import ModbusWorker
    from hmi.ui.main_window import MainWindow

    ip = plc_cfg.get("ip", "192.168.0.252")
    port = plc_cfg.get("port", 502)
    unit_id = plc_cfg.get("unit_id", 1)
    profile_name = str(plc_cfg.get("profile", "generic_kinco"))
    if profile_name.endswith(".json"):
        profile_name = profile_name[:-5]

    candidate = CONFIG_DIR / "plc_profiles" / f"{profile_name}.json"
    if candidate.exists():
        profile = PLCProfile.from_json(candidate)
        logger.info("Perfil activo: %s (%s)", profile.name, candidate.name)
    else:
        logger.error("Perfil '%s' no existe en %s", profile_name, candidate)
        profile = PLCProfile(
            name=f"(no encontrado: {profile_name})",
            description="Revisa plc.profile en config/app_config.json",
            notes="",
            tags={},
        )

    adapter = ModbusTCPAdapter(
        profile=profile,
        host=ip,
        port=port,
        unit_id=unit_id,
        timeout=plc_cfg.get("timeout_ms", 3000) / 1000.0,
    )

    worker = ModbusWorker(
        adapter=adapter,
        poll_interval_ms=poll_cfg.get("interval_ms", 100),
        reconnect_ms=plc_cfg.get("reconnect_ms", 5000),
    )

    window = MainWindow(
        worker,
        ip=ip,
        port=port,
        profile_name=profile_name,
    )
    window.showFullScreen()

    if profile.tags:
        worker.start()

    exit_code = app.exec()

    worker.stop()
    adapter.disconnect()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
