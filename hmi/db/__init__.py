"""Persistencia local de Ma1: eventos, ciclos y telemetria.

Sin Qt. La recoleccion es opcional (``telemetry.enabled``) y tolerante a
fallos: nunca bloquea el polling ni el mando.
"""

from __future__ import annotations

from hmi.db.collector import TelemetryCollector
from hmi.db.export import to_csv
from hmi.db.setup import TelemetryHandle, build_telemetry
from hmi.db.store import StoreStats, TelemetryStore

__all__ = [
    "StoreStats",
    "TelemetryCollector",
    "TelemetryHandle",
    "TelemetryStore",
    "build_telemetry",
    "to_csv",
]
