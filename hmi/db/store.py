"""Almacen SQLite de eventos, ciclos y telemetria.

El escritor vive en un hilo propio con una cola acotada: el polling del PLC
y el mando nunca esperan al disco. Si la cola se llena se descartan muestras
de telemetria; los eventos y ciclos se intentan guardar siempre.

La base de datos es opcional: si falla, se deshabilita sola y la maquina
sigue funcionando.
"""

from __future__ import annotations

import json
import logging
import queue
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from hmi.db.retention import purge
from hmi.db.timeutil import utc_now

logger = logging.getLogger(__name__)

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = "1"

ROW_EVENT = "event"
ROW_CYCLE = "cycle"
ROW_TELEMETRY = "telemetry"

MAX_FALLOS_SEGUIDOS = 10


@dataclass(frozen=True)
class StoreStats:
    """Estado de la recoleccion para la API y la web."""

    enabled: bool
    path: str
    size_bytes: int
    events: int
    cycles: int
    telemetry: int
    queue: int
    dropped: int
    last_write: str | None

    def to_dict(self) -> dict:
        return asdict(self)


class TelemetryStore:
    """Escritor por lotes, tolerante a fallos, sobre SQLite en WAL."""

    def __init__(self, path: str | Path, *, queue_max: int = 20000,
                 batch_size: int = 200, flush_interval_s: float = 0.2,
                 retention_days: float = 30.0,
                 events_retention_days: float = 365.0,
                 cycles_retention_days: float = 365.0,
                 retention_interval_s: float = 3600.0,
                 clock=time.monotonic):
        self.path = Path(path)
        self._batch_size = max(1, int(batch_size))
        self._flush_interval_s = max(0.01, float(flush_interval_s))
        self._retention_days = float(retention_days)
        self._events_retention_days = float(events_retention_days)
        self._cycles_retention_days = float(cycles_retention_days)
        self._retention_interval_s = max(60.0, float(retention_interval_s))
        self._clock = clock
        self._queue: queue.Queue[tuple[str, tuple]] = queue.Queue(
            maxsize=max(100, int(queue_max)))
        self._running = threading.Event()
        self._thread: threading.Thread | None = None
        self._stats_lock = threading.Lock()
        self._dropped = 0
        self._errors = 0
        self._disabled = False
        self._last_write: str | None = None

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    def start(self) -> None:
        if self._running.is_set():
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._running.set()
        self._thread = threading.Thread(
            target=self._run, name="ma1-db", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        if not self._running.is_set():
            return
        self._running.clear()
        if self._thread is not None:
            self._thread.join(timeout)
        logger.info("Telemetria detenida (%s)", self.path)

    def flush(self, timeout: float = 5.0) -> None:
        """Espera a que la cola se vacie (util en tests y al parar)."""
        limite = time.monotonic() + timeout
        while self._queue.unfinished_tasks and time.monotonic() < limite:
            time.sleep(0.01)

    def is_enabled(self) -> bool:
        return self._running.is_set() and not self._disabled

    # ------------------------------------------------------------------
    # Entradas (thread-safe, nunca bloquean al PLC)
    # ------------------------------------------------------------------
    def enqueue_event(self, kind: str, *, severity: str = "info",
                      actor: str | None = None, target: str | None = None,
                      value: Any = None, detail: str | None = None) -> bool:
        payload = (
            utc_now(),
            str(kind),
            str(severity),
            actor,
            target,
            _json(value),
            detail,
            None,
            None,
        )
        return self._put(ROW_EVENT, payload, important=True)

    def enqueue_cycle(self, *, machine_id: str, start_utc: str,
                      end_utc: str | None, completed: bool | None,
                      max_step_wire: int, max_step_grip: int,
                      alarm_count: int, servo_moves: int,
                      detail: str | None = None) -> bool:
        payload = (
            machine_id,
            start_utc,
            end_utc,
            None if completed is None else int(bool(completed)),
            int(max_step_wire),
            int(max_step_grip),
            int(alarm_count),
            int(servo_moves),
            detail,
            None,
            None,
        )
        return self._put(ROW_CYCLE, payload, important=True)

    def enqueue_telemetry(self, tag: str, value: float,
                          ts_utc: str | None = None) -> bool:
        payload = (ts_utc or utc_now(), str(tag), float(value), None)
        return self._put(ROW_TELEMETRY, payload, important=False)

    def _put(self, kind: str, payload: tuple, *, important: bool) -> bool:
        if not self.is_enabled():
            return False
        try:
            self._queue.put_nowait((kind, payload))
            return True
        except queue.Full:
            if not important:
                with self._stats_lock:
                    self._dropped += 1
                return False
            try:
                self._queue.put((kind, payload), timeout=0.2)
                return True
            except queue.Full:
                with self._stats_lock:
                    self._dropped += 1
                return False

    # ------------------------------------------------------------------
    # Hilo escritor
    # ------------------------------------------------------------------
    def _run(self) -> None:
        conexion: sqlite3.Connection | None = None
        ultima_purga = self._clock()
        try:
            conexion = self._open()
            logger.info("Telemetria activa en %s", self.path)
            while self._running.is_set() or not self._queue.empty():
                items = self._collect()
                if items:
                    self._write(conexion, items)
                ahora = self._clock()
                if ahora - ultima_purga >= self._retention_interval_s:
                    self._purge(conexion)
                    ultima_purga = ahora
        except Exception:  # noqa: BLE001 - nunca debe tumbar la maquina
            logger.exception("La telemetria se ha detenido por un error")
        finally:
            if conexion is not None:
                items = self._collect()
                if items:
                    self._write(conexion, items)
                try:
                    conexion.close()
                except Exception:  # noqa: BLE001
                    logger.debug("Fallo cerrando la base de datos", exc_info=True)

    def _open(self) -> sqlite3.Connection:
        conexion = sqlite3.connect(self.path, timeout=10.0)
        conexion.row_factory = sqlite3.Row
        conexion.execute("PRAGMA journal_mode=WAL")
        conexion.execute("PRAGMA synchronous=NORMAL")
        conexion.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conexion.execute(
            "INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', ?)",
            (SCHEMA_VERSION,),
        )
        conexion.commit()
        return conexion

    def _collect(self) -> list[tuple[str, tuple]]:
        items: list[tuple[str, tuple]] = []
        try:
            items.append(self._queue.get(timeout=self._flush_interval_s))
        except queue.Empty:
            return items
        while len(items) < self._batch_size:
            try:
                items.append(self._queue.get_nowait())
            except queue.Empty:
                break
        return items

    def _write(self, conexion: sqlite3.Connection,
               items: list[tuple[str, tuple]]) -> None:
        eventos = [p for k, p in items if k == ROW_EVENT]
        ciclos = [p for k, p in items if k == ROW_CYCLE]
        telemetria = [p for k, p in items if k == ROW_TELEMETRY]
        try:
            with conexion:
                if eventos:
                    conexion.executemany(
                        "INSERT INTO events (ts_utc, kind, severity, actor, "
                        "target, value, detail, seq, synced_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", eventos)
                if ciclos:
                    conexion.executemany(
                        "INSERT INTO cycles (machine_id, start_utc, end_utc, "
                        "completed, max_step_wire, max_step_grip, alarm_count, "
                        "servo_moves, detail, seq, synced_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", ciclos)
                if telemetria:
                    conexion.executemany(
                        "INSERT INTO telemetry (ts_utc, tag, value, synced_at) "
                        "VALUES (?, ?, ?, ?)", telemetria)
            self._errors = 0
            self._last_write = utc_now()
        except Exception:  # noqa: BLE001 - se reintenta o se deshabilita
            self._errors += 1
            logger.exception("Error escribiendo %d filas en la base de datos",
                             len(items))
            if self._errors >= MAX_FALLOS_SEGUIDOS and not self._disabled:
                self._disabled = True
                logger.error("Recoleccion deshabilitada tras %d fallos seguidos",
                             self._errors)
        finally:
            for _ in items:
                self._queue.task_done()

    def _purge(self, conexion: sqlite3.Connection) -> None:
        resultado = purge(
            conexion,
            telemetry_days=self._retention_days,
            events_days=self._events_retention_days,
            cycles_days=self._cycles_retention_days,
        )
        if any(resultado.values()):
            logger.info("Retencion aplicada: %s", resultado)

    # ------------------------------------------------------------------
    # Consultas (conexiones de solo lectura aparte)
    # ------------------------------------------------------------------
    def _connect_ro(self) -> sqlite3.Connection:
        uri = f"file:{self.path}?mode=ro"
        conexion = sqlite3.connect(uri, uri=True, timeout=5.0)
        conexion.row_factory = sqlite3.Row
        return conexion

    def query_events(self, *, from_utc: str | None = None,
                     to_utc: str | None = None, kind: str | None = None,
                     limit: int = 200) -> list[dict]:
        sql = "SELECT * FROM events WHERE 1=1"
        args: list[Any] = []
        if from_utc:
            sql += " AND ts_utc >= ?"
            args.append(from_utc)
        if to_utc:
            sql += " AND ts_utc <= ?"
            args.append(to_utc)
        if kind:
            sql += " AND kind = ?"
            args.append(kind)
        sql += " ORDER BY ts_utc DESC, id DESC LIMIT ?"
        args.append(int(limit))
        return self._fetch(sql, args)

    def query_cycles(self, *, from_utc: str | None = None,
                     to_utc: str | None = None,
                     limit: int = 200) -> list[dict]:
        sql = "SELECT * FROM cycles WHERE 1=1"
        args: list[Any] = []
        if from_utc:
            sql += " AND start_utc >= ?"
            args.append(from_utc)
        if to_utc:
            sql += " AND start_utc <= ?"
            args.append(to_utc)
        sql += " ORDER BY start_utc DESC, id DESC LIMIT ?"
        args.append(int(limit))
        return self._fetch(sql, args)

    def query_telemetry(self, *, tag: str | None = None,
                        from_utc: str | None = None,
                        to_utc: str | None = None,
                        limit: int = 5000) -> list[dict]:
        sql = "SELECT * FROM telemetry WHERE 1=1"
        args: list[Any] = []
        if tag:
            sql += " AND tag = ?"
            args.append(tag)
        if from_utc:
            sql += " AND ts_utc >= ?"
            args.append(from_utc)
        if to_utc:
            sql += " AND ts_utc <= ?"
            args.append(to_utc)
        sql = ("SELECT * FROM (" + sql +
               " ORDER BY ts_utc DESC, id DESC LIMIT ?) ORDER BY ts_utc ASC")
        args.append(int(limit))
        return self._fetch(sql, args)

    def _fetch(self, sql: str, args: list[Any]) -> list[dict]:
        if not self.path.exists():
            return []
        conexion = self._connect_ro()
        try:
            return [dict(fila) for fila in conexion.execute(sql, args)]
        finally:
            conexion.close()

    def stats(self) -> StoreStats:
        with self._stats_lock:
            dropped = self._dropped
            last_write = self._last_write
        eventos, ciclos, telemetria = self._counts()
        tamano = 0
        for sufijo in ("", "-wal", "-shm"):
            ruta = Path(str(self.path) + sufijo)
            if ruta.exists():
                tamano += ruta.stat().st_size
        return StoreStats(
            enabled=self.is_enabled(),
            path=str(self.path),
            size_bytes=tamano,
            events=eventos,
            cycles=ciclos,
            telemetry=telemetria,
            queue=self._queue.qsize(),
            dropped=dropped,
            last_write=last_write,
        )

    def _counts(self) -> tuple[int, int, int]:
        if not self.path.exists() or self._disabled:
            return (0, 0, 0)
        try:
            conexion = self._connect_ro()
        except sqlite3.Error:
            return (0, 0, 0)
        try:
            return (
                conexion.execute("SELECT COUNT(*) FROM events").fetchone()[0],
                conexion.execute("SELECT COUNT(*) FROM cycles").fetchone()[0],
                conexion.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0],
            )
        except sqlite3.Error:
            return (0, 0, 0)
        finally:
            conexion.close()


def _json(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, default=str)
    except TypeError:
        return str(value)
