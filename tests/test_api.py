"""Tests de la API web (sin PLC ni Qt)."""

from __future__ import annotations

from concurrent.futures import Future
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hmi.api.app import create_app
from hmi.api.auth import AuthConfig, hash_pin
from hmi.core.events import EVENT_DATA
from hmi.core.service import MachineService
from hmi.core.state import MachineState
from hmi.logic import tags
from hmi.logic.machine import MachineModel

MODELO = MachineModel.from_json(
    Path(__file__).resolve().parents[1] / "config" / "machines" / "ma1.json")
PIN = "1234"
AUTH = AuthConfig(
    operator_pin_hash=hash_pin(PIN, iterations=1000),
    secret="secreto-de-test",
    session_hours=1,
    max_attempts=3,
    lockout_seconds=60,
)


class FakeRuntime:
    """Runtime sin PLC: escrituras y futuros de lectura en memoria."""

    def __init__(self) -> None:
        self.writes: list[tuple[str, object]] = []
        self.listeners: list = []
        self.raw_requests: list = []

    def subscribe(self, listener) -> None:
        self.listeners.append(listener)

    def write(self, tag: str, value: object) -> None:
        self.writes.append((tag, value))

    def raw_read(self, requests: list[dict]) -> Future:
        self.raw_requests.append(requests)
        futuro: Future = Future()
        item = requests[0]
        futuro.set_result([{
            **item,
            "values": [42] * int(item.get("count", 1)),
            "error": "",
        }])
        return futuro

    def emit(self, event: str, payload: object) -> None:
        for listener in list(self.listeners):
            listener(event, payload)


def _montar(auth: AuthConfig | None = AUTH, telemetry=None):
    runtime = FakeRuntime()
    servicio = MachineService(runtime, MachineState(MODELO), MODELO)
    servicio.bind()
    app = create_app(servicio, auth=auth, telemetry=telemetry)
    return app, servicio, runtime


@pytest.fixture
def api():
    app, servicio, runtime = _montar()
    with TestClient(app) as cliente:
        yield cliente, servicio, runtime


def _login(cliente: TestClient, pin: str = PIN):
    return cliente.post("/api/v1/login", json={"pin": pin})


def _tomar(cliente: TestClient, *, local: bool = True):
    return cliente.post("/api/v1/control/take", json={"local": local})


def test_estado_es_publico(api):
    cliente, _servicio, _runtime = api

    respuesta = cliente.get("/api/v1/state")

    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert "machine" in datos
    assert "control" in datos


def test_pin_incorrecto(api):
    cliente, _servicio, _runtime = api

    respuesta = _login(cliente, "0000")

    assert respuesta.status_code == 401


def test_bloqueo_tras_intentos_fallidos(api):
    cliente, _servicio, _runtime = api

    for _ in range(3):
        assert _login(cliente, "0000").status_code == 401

    assert _login(cliente, "0000").status_code == 429


def test_login_y_arranque_del_panel(api):
    cliente, _servicio, runtime = api

    assert _login(cliente).status_code == 200
    assert _tomar(cliente, local=True).status_code == 200
    runtime.emit(EVENT_DATA, {tags.MODE_MANUAL: 0})

    respuesta = cliente.post("/api/v1/commands/start", json={"params": {}})

    assert respuesta.status_code == 200
    assert (tags.CMD_START, True) in runtime.writes


def test_arranque_remoto_deshabilitado(api):
    cliente, _servicio, runtime = api

    _login(cliente)
    _tomar(cliente, local=False)
    runtime.emit(EVENT_DATA, {tags.MODE_MANUAL: 0})

    respuesta = cliente.post("/api/v1/commands/start", json={"params": {}})

    assert respuesta.status_code == 403
    assert "remoto" in respuesta.json()["detail"]


def test_comando_sin_login(api):
    cliente, _servicio, _runtime = api

    respuesta = cliente.post("/api/v1/commands/stop", json={"params": {}})

    assert respuesta.status_code == 401


def test_forzado_de_salida_en_automatico_falla(api):
    cliente, _servicio, runtime = api

    _login(cliente)
    _tomar(cliente)
    runtime.emit(EVENT_DATA, {tags.MODE_MANUAL: 0})

    respuesta = cliente.post("/api/v1/commands/force_output",
                             json={"params": {"tag": "CMD_Y3", "state": True}})

    assert respuesta.status_code == 409


def test_diagnostico_requiere_login(api):
    cliente, _servicio, runtime = api

    sin_sesion = cliente.get("/api/v1/diagnostics/read",
                            params={"area": "holding", "address": 150})
    assert sin_sesion.status_code == 401

    _login(cliente)
    con_sesion = cliente.get("/api/v1/diagnostics/read",
                             params={"area": "holding", "address": 150,
                                     "count": 2})
    assert con_sesion.status_code == 200
    assert con_sesion.json()["values"] == [42, 42]
    assert runtime.raw_requests[0][0]["address"] == 150


def test_soltar_el_mando(api):
    cliente, servicio, _runtime = api

    _login(cliente)
    _tomar(cliente)

    assert cliente.post("/api/v1/control/release").status_code == 200
    assert servicio.status()["control"]["holder"] is None


def test_sesion_tras_login(api):
    cliente, _servicio, _runtime = api

    assert cliente.get("/api/v1/session").status_code == 401

    _login(cliente)
    respuesta = cliente.get("/api/v1/session")

    assert respuesta.status_code == 200
    assert respuesta.json()["role"] == "operator"


def test_websocket_envia_estado(api):
    cliente, _servicio, _runtime = api

    with cliente.websocket_connect("/ws/state") as ws:
        datos = ws.receive_json()

    assert "machine" in datos
    assert "control" in datos


def test_sin_pin_la_web_es_solo_lectura():
    app, _servicio, runtime = _montar(auth=AuthConfig(secret="s"))

    with TestClient(app) as cliente:
        assert cliente.get("/api/v1/state").status_code == 200
        assert _login(cliente).status_code == 503


def test_historial_desactivado(api):
    cliente, _servicio, _runtime = api

    _login(cliente)

    assert cliente.get("/api/v1/db/status").json() == {"enabled": False}
    assert cliente.get("/api/v1/history/events").status_code == 503


def test_historial_y_export(tmp_path):
    from hmi.db.store import TelemetryStore

    store = TelemetryStore(tmp_path / "ma1.db")
    store.start()
    try:
        store.enqueue_event("command", actor="movil", target="start")
        store.flush()
        app, _servicio, _runtime = _montar(telemetry=store)

        with TestClient(app) as cliente:
            _login(cliente)

            estado = cliente.get("/api/v1/db/status").json()
            assert estado["enabled"] is True
            assert estado["events"] == 1

            eventos = cliente.get("/api/v1/history/events").json()["rows"]
            assert eventos[0]["target"] == "start"

            csv = cliente.get("/api/v1/export?table=events")
            assert csv.status_code == 200
            assert "text/csv" in csv.headers["content-type"]
            assert "ts_utc" in csv.text
            assert "start" in csv.text
    finally:
        store.stop()


def test_servidor_embebido_responde():
    import socket
    import time
    import urllib.request

    from hmi.api.server import EmbeddedServer

    app, _servicio, _runtime = _montar()
    with socket.socket() as sonda:
        sonda.bind(("127.0.0.1", 0))
        puerto = sonda.getsockname()[1]

    servidor = EmbeddedServer(app, "127.0.0.1", puerto, log_level="warning")
    servidor.start()
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{puerto}/api/v1/health",
                        timeout=0.5) as respuesta:
                    assert respuesta.status == 200
                    return
            except OSError:
                time.sleep(0.05)
        pytest.fail("el servidor embebido no respondio")
    finally:
        servidor.stop()


def test_pin_por_defecto_es_0000():
    from hmi.api.auth import auth_from_config, verify_pin

    auth = auth_from_config({})
    assert auth.using_default_pin is True
    assert verify_pin("0000", auth.operator_pin_hash) is True
    assert verify_pin("1234", auth.operator_pin_hash) is False

    app, _servicio, _runtime = _montar(auth=auth)
    with TestClient(app) as cliente:
        assert _login(cliente, "0000").status_code == 200
