"""Exportacion CSV de las tablas de historico."""

from __future__ import annotations

import csv
import io

COLUMNS: dict[str, list[str]] = {
    "events": [
        "id", "ts_utc", "kind", "severity", "actor", "target", "value",
        "detail", "seq", "synced_at",
    ],
    "cycles": [
        "id", "machine_id", "start_utc", "end_utc", "completed",
        "max_step_wire", "max_step_grip", "alarm_count", "servo_moves",
        "detail", "seq", "synced_at",
    ],
    "telemetry": ["id", "ts_utc", "tag", "value", "synced_at"],
}


def to_csv(rows: list[dict], table: str) -> str:
    """Serializa filas a CSV con cabecera estable (UTF-8)."""
    columnas = COLUMNS.get(table)
    if columnas is None:
        raise ValueError(f"tabla desconocida: {table}")
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columnas, extrasaction="ignore")
    writer.writeheader()
    for fila in rows:
        writer.writerow({c: "" if fila.get(c) is None else fila.get(c)
                         for c in columnas})
    return buffer.getvalue()
