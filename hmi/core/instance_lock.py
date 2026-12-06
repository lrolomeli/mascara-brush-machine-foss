"""Cerrojo de instancia unica para el proceso que posee el PLC.

Dos procesos con el mismo PLC abierto son un fallo de seguridad: comandos
duplicados, estados divergentes y timeouts. El primero que arranca toma un
``flock`` sobre un fichero temporal; el segundo se niega a arrancar.

El bloqueo lo libera el sistema operativo si el proceso muere, asi que no
quedan cerrojos huerfanos.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

try:  # pragma: no cover - en Windows no hay fcntl
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]


class InstanceLock:
    """Bloqueo exclusivo por maquina para el dueno del enlace Modbus."""

    def __init__(self, name: str = "ma1-modbus"):
        self.path = Path(tempfile.gettempdir()) / f"{name}.lock"
        self._file = None

    @property
    def held(self) -> bool:
        return self._file is not None

    def acquire(self) -> bool:
        """True si este proceso pasa a ser el dueno del PLC."""
        if fcntl is None:  # pragma: no cover - sin soporte de fcntl
            return True
        if self._file is not None:
            return True
        archivo = open(self.path, "a+", encoding="utf-8")
        try:
            fcntl.flock(archivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            archivo.close()
            return False
        archivo.seek(0)
        archivo.truncate()
        archivo.write(str(os.getpid()))
        archivo.flush()
        self._file = archivo
        return True

    def release(self) -> None:
        if self._file is None:
            return
        if fcntl is not None:
            try:
                fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
            except OSError:  # pragma: no cover
                pass
        self._file.close()
        self._file = None
