"""Servidor web embebido en el proceso del HMI.

El HMI Qt es el dueno del enlace Modbus; si ademas expone la API en un
hilo, el movil y el panel comparten runtime y nunca hay dos maestros.
"""

from __future__ import annotations

import logging
import threading

import uvicorn
from fastapi import FastAPI

logger = logging.getLogger(__name__)


class EmbeddedServer:
    """Ejecuta uvicorn en un hilo daemon y permite pararlo al cerrar el HMI."""

    def __init__(self, app: FastAPI, host: str = "0.0.0.0", port: int = 8080,
                 log_level: str = "info"):
        config = uvicorn.Config(app, host=host, port=port, log_level=log_level)
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(
            target=self._server.run, name="ma1-web", daemon=True)

    def start(self) -> None:
        self._thread.start()
        logger.info("Web embebida arrancada")

    def stop(self, timeout: float = 5.0) -> None:
        if not self._thread.is_alive():
            return
        self._server.should_exit = True
        self._thread.join(timeout)
        logger.info("Web embebida detenida")
