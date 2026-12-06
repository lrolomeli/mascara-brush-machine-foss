"""Tests del almacen SQLite (eventos, ciclos, telemetria y CSV)."""

from __future__ import annotations

from hmi.db.export import to_csv
from hmi.db.store import TelemetryStore

INICIO = "2026-01-01T10:00:00.000Z"
FIN = "2026-01-01T10:00:14.000Z"


def _store(tmp_path, **kwargs) -> TelemetryStore:
    store = TelemetryStore(tmp_path / "ma1.db", **kwargs)
    store.start()
    return store


def test_guarda_y_consulta(tmp_path):
    store = _store(tmp_path)
    try:
        assert store.enqueue_event(
            "alarm_set", severity="critical", target="H3",
            detail="Falta Nylon", value={"since": INICIO})
        assert store.enqueue_cycle(
            machine_id="ma1", start_utc=INICIO, end_utc=FIN,
            completed=True, max_step_wire=80, max_step_grip=90,
            alarm_count=1, servo_moves=2)
        assert store.enqueue_telemetry("sensor.S8", 1.0, INICIO)
        store.flush()

        eventos = store.query_events()
        assert len(eventos) == 1
        assert eventos[0]["kind"] == "alarm_set"
        assert eventos[0]["severity"] == "critical"
        assert eventos[0]["target"] == "H3"
        assert '"since"' in eventos[0]["value"]

        ciclos = store.query_cycles()
        assert len(ciclos) == 1
        assert ciclos[0]["completed"] == 1
        assert ciclos[0]["max_step_wire"] == 80
        assert ciclos[0]["alarm_count"] == 1

        telemetria = store.query_telemetry(tag="sensor.S8")
        assert len(telemetria) == 1
        assert telemetria[0]["value"] == 1.0
    finally:
        store.stop()


def test_filtros_y_limite(tmp_path):
    store = _store(tmp_path)
    try:
        for i in range(5):
            store.enqueue_event("command", target=f"accion-{i}")
        store.flush()

        assert len(store.query_events(limit=2)) == 2
        assert len(store.query_events(kind="mode")) == 0
        assert store.query_events(kind="command")[0]["target"] == "accion-4"
    finally:
        store.stop()


def test_stats(tmp_path):
    store = _store(tmp_path)
    try:
        store.enqueue_event("connection", target="up")
        store.enqueue_telemetry("step.wire", 3.0)
        store.flush()

        stats = store.stats()
        assert stats.enabled is True
        assert stats.events == 1
        assert stats.cycles == 0
        assert stats.telemetry == 1
        assert stats.size_bytes > 0
        assert stats.path.endswith("ma1.db")
    finally:
        store.stop()


def test_sin_arrancar_no_acepta(tmp_path):
    store = TelemetryStore(tmp_path / "ma1.db")

    assert store.enqueue_event("mode") is False
    assert store.enqueue_telemetry("x", 1.0) is False
    assert store.stats().enabled is False


def test_csv_con_cabecera(tmp_path):
    store = _store(tmp_path)
    try:
        store.enqueue_event("mode", target="AUTOMATIC")
        store.flush()
        texto = to_csv(store.query_events(), "events")
        assert "ts_utc" in texto.splitlines()[0]
        assert "AUTOMATIC" in texto
    finally:
        store.stop()
