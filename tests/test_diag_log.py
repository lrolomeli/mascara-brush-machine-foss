"""Tests del log de texto del diagnostico."""

from __future__ import annotations

from hmi.core.events import EVENT_RAW
from hmi.diag_log import DiagnosticsLog, build_diagnostics_log


class FakeRuntime:
    def __init__(self) -> None:
        self.listener = None

    def subscribe(self, listener) -> None:
        self.listener = listener

    def unsubscribe(self, listener) -> None:
        self.listener = None

    def emit(self, event: str, payload: object) -> None:
        if self.listener is not None:
            self.listener(event, payload)


def _item(valor: int = 42, **extra) -> dict:
    base = {
        "label": "VW100",
        "area": "holding",
        "address": 150,
        "count": 1,
        "dtype": "word",
        "values": [valor],
        "error": "",
        "source": "qt",
    }
    base.update(extra)
    return base


def _texto(ruta) -> str:
    return ruta.read_text(encoding="utf-8")


def test_modo_all_escribe_cada_lote(tmp_path):
    ruta = tmp_path / "diag.log"
    diag = DiagnosticsLog(ruta, mode="all")
    try:
        assert diag.log_results([_item(1)]) is True
        assert diag.log_results([_item(1)]) is True
        texto = _texto(ruta)
        assert texto.count("VW100") == 2
        assert "0x0001" in texto
        assert "0b0000000000000001" in texto
    finally:
        diag.close()


def test_modo_changes_evita_repetidos(tmp_path):
    ruta = tmp_path / "diag.log"
    diag = DiagnosticsLog(ruta, mode="changes")
    try:
        assert diag.log_results([_item(1)]) is True
        assert diag.log_results([_item(1)]) is False
        assert diag.log_results([_item(2)]) is True
        assert _texto(ruta).count("VW100") == 2
    finally:
        diag.close()


def test_record_fuerza_el_guardado(tmp_path):
    ruta = tmp_path / "diag.log"
    diag = DiagnosticsLog(ruta, mode="changes")
    try:
        assert diag.log_results([_item(1, record=True)]) is True
        assert diag.log_results([_item(1, record=True)]) is True
        assert _texto(ruta).count("VW100") == 2
    finally:
        diag.close()


def test_nota_error_y_origen(tmp_path):
    ruta = tmp_path / "diag.log"
    diag = DiagnosticsLog(ruta, mode="all")
    try:
        diag.log_results([_item(0, record=True, note="fallo pinza")])
        diag.log_results([{
            "label": "VW999", "area": "holding", "address": 599,
            "count": 1, "dtype": "word", "values": [],
            "error": "timeout", "source": "api", "client": "op-1234",
        }])
        texto = _texto(ruta)
        assert 'nota="fallo pinza"' in texto
        assert "[api:op-1234]" in texto
        assert "ERROR timeout" in texto
    finally:
        diag.close()


def test_modo_off_no_crea_fichero(tmp_path):
    ruta = tmp_path / "diag.log"
    diag = DiagnosticsLog(ruta, mode="off")
    try:
        assert diag.log_results([_item(1)]) is False
        assert not ruta.exists()
    finally:
        diag.close()


def test_attach_escribe_al_recibir_evento(tmp_path):
    ruta = tmp_path / "diag.log"
    runtime = FakeRuntime()
    diag = DiagnosticsLog(ruta, mode="all")
    diag.attach(runtime)
    try:
        runtime.emit(EVENT_RAW, [_item(7)])
        assert "VW100" in _texto(ruta)
    finally:
        diag.close()


def test_rotacion_por_tamano(tmp_path):
    ruta = tmp_path / "diag.log"
    diag = DiagnosticsLog(ruta, mode="all", max_bytes=1024, backups=2)
    try:
        for valor in range(300):
            diag.log_results([_item(valor)])
        assert ruta.exists()
        assert (tmp_path / "diag.log.1").exists()
    finally:
        diag.close()


def test_build_desde_config(tmp_path):
    runtime = FakeRuntime()
    config = {"diagnostics_log": {
        "enabled": True, "path": "logs/diag.log", "mode": "all"}}

    diag = build_diagnostics_log(config, runtime, tmp_path)

    assert diag is not None
    try:
        runtime.emit(EVENT_RAW, [_item(3)])
        assert (tmp_path / "logs" / "diag.log").exists()
    finally:
        diag.close()


def test_build_deshabilitado(tmp_path):
    config = {"diagnostics_log": {"enabled": False}}

    assert build_diagnostics_log(config, FakeRuntime(), tmp_path) is None


def test_etiqueta_redundante_y_bool(tmp_path):
    ruta = tmp_path / "diag.log"
    diag = DiagnosticsLog(ruta, mode="all")
    try:
        diag.log_results([{
            "label": "holding:150", "area": "holding", "address": 150,
            "count": 1, "dtype": "word", "values": [7],
            "error": "", "source": "api", "client": "op-1",
        }])
        diag.log_results([{
            "label": "discrete:8", "area": "discrete", "address": 8,
            "count": 1, "dtype": "bool", "values": [True],
            "error": "", "source": "api", "client": "op-1",
        }])
        lineas = _texto(ruta).splitlines()
        assert lineas[0].count("holding:150") == 1
        assert "discrete:8" in lineas[1]
        assert "bool=ON" in lineas[1]
    finally:
        diag.close()
