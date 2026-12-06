"""Construccion de la recoleccion de datos a partir de la configuracion.

Un unico punto de entrada para el HMI y el servicio web: si
``telemetry.enabled`` es falso o algo falla, devuelve ``None`` y la maquina
arranca igual.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from hmi.db.collector import TelemetryCollector
from hmi.db.store import TelemetryStore

logger = logging.getLogger(__name__)


@dataclass
class TelemetryHandle:
    """Par almacen + colector, con parada ordenada."""

    store: TelemetryStore
    collector: TelemetryCollector
    path: Path

    def stop(self) -> None:
        self.collector.close_open_cycle()
        self.collector.detach()
        self.store.stop()


def build_telemetry(config: dict, runtime, model,
                    project_root: str | Path) -> TelemetryHandle | None:
    cfg = config.get("telemetry") or {}
    if not cfg.get("enabled", False):
        logger.info("Recoleccion de datos desactivada (telemetry.enabled=false)")
        return None
    try:
        ruta = Path(cfg.get("path", "data/ma1.db"))
        if not ruta.is_absolute():
            ruta = Path(project_root) / ruta
        store = TelemetryStore(
            ruta,
            queue_max=int(cfg.get("queue_max", 20000)),
            retention_days=float(cfg.get("retention_days", 30)),
            events_retention_days=float(cfg.get("events_retention_days", 365)),
            cycles_retention_days=float(cfg.get("cycles_retention_days", 365)),
        )
        store.start()
        colector = TelemetryCollector(
            store,
            model,
            machine_id=str(config.get("machine", "ma1")),
            rate_hz=float(cfg.get("rate_hz", 1.0)),
        )
        colector.attach(runtime)
        logger.info("Recoleccion activa: %s", ruta)
        return TelemetryHandle(store, colector, ruta)
    except Exception:  # noqa: BLE001 - nunca impide arrancar la maquina
        logger.exception("No se pudo iniciar la recoleccion; la maquina sigue")
        return None
