-- Esquema de la base de datos de Ma1.
--
-- Formato comun:
--   * ts_utc / start_utc / end_utc: ISO 8601 UTC con milisegundos y sufijo Z.
--   * value: JSON serializado cuando aplica.
--   * seq + synced_at: reservados para el envio opcional a un servidor central.

PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- Eventos discretos: alarmas, comandos, cambios de modo, mando y conexion.
CREATE TABLE IF NOT EXISTS events (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc    TEXT NOT NULL,
    kind      TEXT NOT NULL,
    severity  TEXT NOT NULL DEFAULT 'info',
    actor     TEXT,
    target    TEXT,
    value     TEXT,
    detail    TEXT,
    seq       INTEGER,
    synced_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts_utc);
CREATE INDEX IF NOT EXISTS idx_events_kind_ts ON events(kind, ts_utc);

-- Ciclos de la rutina: de RESET a RESET.
CREATE TABLE IF NOT EXISTS cycles (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    machine_id    TEXT,
    start_utc     TEXT NOT NULL,
    end_utc       TEXT,
    completed     INTEGER,
    max_step_wire INTEGER,
    max_step_grip INTEGER,
    alarm_count   INTEGER NOT NULL DEFAULT 0,
    servo_moves   INTEGER NOT NULL DEFAULT 0,
    detail        TEXT,
    seq           INTEGER,
    synced_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_cycles_start ON cycles(start_utc);

-- Telemetria: solo cambios en digitales; analogicos a la frecuencia configurada.
CREATE TABLE IF NOT EXISTS telemetry (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc    TEXT NOT NULL,
    tag       TEXT NOT NULL,
    value     REAL,
    synced_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_telemetry_ts ON telemetry(ts_utc);
CREATE INDEX IF NOT EXISTS idx_telemetry_tag_ts ON telemetry(tag, ts_utc);
