"""Purga por antiguedad de la base de datos."""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone

from hmi.db.timeutil import days_ago

logger = logging.getLogger(__name__)

# Tabla -> (columna de tiempo, nombre en el resultado). Lista cerrada: los
# nombres no vienen nunca de fuera.
_TABLAS = (
    ("telemetry", "ts_utc", "telemetry_days"),
    ("events", "ts_utc", "events_days"),
    ("cycles", "start_utc", "cycles_days"),
)


def purge(conexion: sqlite3.Connection, *, telemetry_days: float = 30.0,
          events_days: float = 365.0, cycles_days: float = 365.0,
          now: datetime | None = None,
          only_synced: bool = False) -> dict[str, int]:
    """Borra filas anteriores al corte de cada tabla.

    ``only_synced`` protege lo que aun no se ha enviado al servidor central.
    Devuelve cuantas filas se han borrado por tabla.
    """
    dias = {
        "telemetry_days": telemetry_days,
        "events_days": events_days,
        "cycles_days": cycles_days,
    }
    filtro = " AND synced_at IS NOT NULL" if only_synced else ""
    borradas: dict[str, int] = {}
    with conexion:
        for tabla, columna, clave in _TABLAS:
            corte = days_ago(dias[clave], now)
            cursor = conexion.execute(
                f"DELETE FROM {tabla} WHERE {columna} < ?{filtro}", (corte,))
            borradas[tabla] = max(0, cursor.rowcount)
    try:
        conexion.execute("PRAGMA optimize")
    except sqlite3.Error:  # pragma: no cover - depende de la version
        logger.debug("PRAGMA optimize no disponible", exc_info=True)
    return borradas


def checkpoint(conexion: sqlite3.Connection) -> None:
    """Trunca el WAL tras una purga grande (no usar en cada ciclo)."""
    try:
        conexion.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.Error:  # pragma: no cover
        logger.debug("No se pudo truncar el WAL", exc_info=True)


def purge_now() -> str:
    """Marca temporal del momento de purga (para logs)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
