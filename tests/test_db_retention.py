"""Tests de la purga por antiguedad."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from hmi.db.retention import purge
from hmi.db.store import SCHEMA_PATH


def _conexion(tmp_path) -> sqlite3.Connection:
    conexion = sqlite3.connect(tmp_path / "retencion.db")
    conexion.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    return conexion


def _iso(momento: datetime) -> str:
    return momento.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def test_purga_por_tabla(tmp_path):
    conexion = _conexion(tmp_path)
    ahora = datetime(2026, 6, 1, tzinfo=timezone.utc)
    telemetria_vieja = _iso(ahora - timedelta(days=40))
    telemetria_nueva = _iso(ahora - timedelta(days=1))
    historico_viejo = _iso(ahora - timedelta(days=400))

    conexion.execute("INSERT INTO telemetry (ts_utc, tag, value) VALUES (?, ?, ?)",
                     (telemetria_vieja, "sensor.S8", 1.0))
    conexion.execute("INSERT INTO telemetry (ts_utc, tag, value) VALUES (?, ?, ?)",
                     (telemetria_nueva, "sensor.S8", 0.0))
    conexion.execute("INSERT INTO events (ts_utc, kind) VALUES (?, ?)",
                     (historico_viejo, "old"))
    conexion.execute("INSERT INTO events (ts_utc, kind) VALUES (?, ?)",
                     (_iso(ahora), "new"))
    conexion.execute("INSERT INTO cycles (start_utc) VALUES (?)",
                     (historico_viejo,))
    conexion.execute("INSERT INTO cycles (start_utc) VALUES (?)", (_iso(ahora),))
    conexion.commit()

    borradas = purge(conexion, telemetry_days=30, events_days=365,
                     cycles_days=365, now=ahora)

    assert borradas == {"telemetry": 1, "events": 1, "cycles": 1}
    assert conexion.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0] == 1
    assert conexion.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 1
    assert conexion.execute("SELECT COUNT(*) FROM cycles").fetchone()[0] == 1


def test_only_synced_protege_lo_pendiente(tmp_path):
    conexion = _conexion(tmp_path)
    ahora = datetime(2026, 6, 1, tzinfo=timezone.utc)
    viejo = _iso(ahora - timedelta(days=400))

    conexion.execute(
        "INSERT INTO events (ts_utc, kind, synced_at) VALUES (?, ?, ?)",
        (viejo, "pendiente", None))
    conexion.execute(
        "INSERT INTO events (ts_utc, kind, synced_at) VALUES (?, ?, ?)",
        (viejo, "enviado", _iso(ahora)))
    conexion.commit()

    borradas = purge(conexion, events_days=365, now=ahora, only_synced=True)

    assert borradas["events"] == 1
    filas = conexion.execute("SELECT kind FROM events").fetchall()
    assert filas == [("pendiente",)]
