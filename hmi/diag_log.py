"""Log en texto plano de las lecturas de diagnostico.

Se suscribe a ``EVENT_RAW`` del runtime y escribe una linea por valor en
``data/logs/diagnostics.log``, con rotacion por tamano. No usa Qt ni la base
de datos y nunca bloquea al actor Modbus.

Modos:

- ``changes``: solo guarda cuando cambian los valores (evita ruido con AUTO).
- ``all``: guarda todas las lecturas.
- ``off``: no guarda nada.

Una peticion con ``record=True`` (boton REGISTRAR o GUARDAR AHORA de la
pestana Diagnostico) fuerza el guardado aunque no cambie nada.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import threading
from pathlib import Path

from hmi.core.events import EVENT_RAW
from hmi.logic.diagnostics import DiagRequest, result_from_values

logger = logging.getLogger(__name__)

LOGGER_NAME = "ma1.diagnostics"
MODOS = ("changes", "all", "off")


class DiagnosticsLog:
    """Escritor de lecturas de diagnostico en un fichero de texto rotado."""

    def __init__(self, path: str | Path, *, mode: str = "changes",
                 max_bytes: int = 5 * 1024 * 1024, backups: int = 5):
        if mode not in MODOS:
            raise ValueError(f"modo de log invalido: {mode}")
        self.path = Path(path)
        self.mode = mode
        self._lock = threading.Lock()
        self._last_signature: tuple | None = None
        self._runtime = None
        self._logger = logging.getLogger(LOGGER_NAME)
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        self._limpiar_handlers()
        if mode != "off":
            self.path.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.handlers.RotatingFileHandler(
                self.path, maxBytes=max(1024, int(max_bytes)),
                backupCount=max(1, int(backups)), encoding="utf-8")
            handler.setFormatter(logging.Formatter(
                "%(asctime)s.%(msecs)03d %(message)s",
                "%Y-%m-%d %H:%M:%S"))
            self._logger.addHandler(handler)

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    def attach(self, runtime) -> None:
        self._runtime = runtime
        runtime.subscribe(self._on_event)

    def detach(self) -> None:
        if self._runtime is not None:
            self._runtime.unsubscribe(self._on_event)
            self._runtime = None

    def close(self) -> None:
        self.detach()
        self._limpiar_handlers()

    def _limpiar_handlers(self) -> None:
        for handler in list(self._logger.handlers):
            self._logger.removeHandler(handler)
            try:
                handler.close()
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------
    # Registro
    # ------------------------------------------------------------------
    def _on_event(self, event: str, payload: object) -> None:
        if event == EVENT_RAW and isinstance(payload, list):
            self.log_results(payload)

    def log_results(self, results: list[dict]) -> bool:
        """Escribe un lote de lecturas; devuelve si se ha guardado."""
        if self.mode == "off" or not results:
            return False
        forzado = any(bool(item.get("record")) for item in results)
        firma = _signature(results)
        with self._lock:
            if (not forzado and self.mode == "changes"
                    and firma == self._last_signature):
                return False
            self._last_signature = firma

        source = str(results[0].get("source") or "qt")
        client = results[0].get("client")
        origen = f"[{source}:{client}]" if client else f"[{source}]"
        nota = str(results[0].get("note") or "").strip()
        if nota:
            self._logger.info("%s nota=%s", origen,
                              json.dumps(nota, ensure_ascii=False))
        for item in results:
            self._logger.info("%s %s", origen, _format_item(item))
        return True


def build_diagnostics_log(config: dict, runtime,
                          project_root: str | Path) -> DiagnosticsLog | None:
    """Crea y conecta el log segun ``diagnostics_log`` de la configuracion."""
    cfg = config.get("diagnostics_log") or {}
    if not cfg.get("enabled", True):
        return None
    try:
        ruta = Path(cfg.get("path", "data/logs/diagnostics.log"))
        if not ruta.is_absolute():
            ruta = Path(project_root) / ruta
        diag_log = DiagnosticsLog(
            ruta,
            mode=str(cfg.get("mode", "changes")),
            max_bytes=int(cfg.get("max_bytes", 5 * 1024 * 1024)),
            backups=int(cfg.get("backups", 5)),
        )
        diag_log.attach(runtime)
        if diag_log.mode != "off":
            logger.info("Log de diagnostico activo: %s (%s)", ruta, diag_log.mode)
        return diag_log
    except Exception:  # noqa: BLE001 - nunca impide arrancar la maquina
        logger.exception("No se pudo iniciar el log de diagnostico")
        return None


def _signature(results: list[dict]) -> tuple:
    return tuple(
        (
            str(item.get("label", "")),
            str(item.get("area", "")),
            int(item.get("address", 0)),
            tuple(item.get("values") or []),
            str(item.get("error") or ""),
        )
        for item in results
    )


def _format_item(item: dict) -> str:
    peticion = DiagRequest(
        label=str(item.get("label", "")),
        area=str(item.get("area", "")),
        address=int(item.get("address", 0)),
        count=int(item.get("count", 1)),
        dtype=str(item.get("dtype", "word")),
    )
    resultado = result_from_values(
        peticion, list(item.get("values") or []), str(item.get("error") or ""))

    etiqueta = f"{peticion.label:<10}"
    destino = f"{peticion.area}:{peticion.address}"
    cabecera = [f"{destino:<16}"]
    if peticion.label and peticion.label != destino:
        cabecera.insert(0, etiqueta)
    if resultado.error:
        return (" ".join(cabecera)
                + f" {peticion.dtype:<6} ERROR {resultado.error}")

    partes = cabecera + [f"{peticion.dtype}={resultado.text}"]
    if resultado.hex_text:
        partes.append(resultado.hex_text)
    if resultado.bin_text:
        partes.append(resultado.bin_text)
    return "  ".join(partes)
