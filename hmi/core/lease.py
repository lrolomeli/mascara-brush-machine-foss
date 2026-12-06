"""Autoridad de mando: un solo operador con control a la vez.

Reglas de planta:

- Solo el titular del *lease* puede enviar comandos. El resto de clientes
  puede leer pero no escribir.
- Si el titular deja de dar senal de vida (pestana cerrada, movil dormido,
  WiFi caido) el lease caduca solo y se libera el mando.
- El panel local de la maquina siempre puede arrebatar el control a un
  cliente remoto: se avisa al remoto y, si no lo cede en ``preempt_s``
  segundos, el panel toma el mando. El operador que esta delante de la
  maquina tiene prioridad.
- Un cliente remoto nunca puede arrebatar el mando al panel local.

Este modulo no conoce Qt, ni HTTP, ni el PLC: es logica pura con un reloj
inyectable, para poder probarla sin esperas reales.
"""

from __future__ import annotations

import functools
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum


def _sincronizado(method):
    """Serializa el acceso publico: el lease lo comparten varios hilos."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


class TakeResult(str, Enum):
    """Resultado de intentar tomar el mando."""

    GRANTED = "granted"      # se le concede ahora
    RENEWED = "renewed"      # ya lo tenia; sigue teniendolo
    PENDING = "pending"      # en espera de preempcion del panel local
    REFUSED = "refused"      # otro titular (o el panel local) manda


@dataclass(frozen=True)
class LeaseStatus:
    """Foto del estado del mando, para API y UI."""

    holder: str | None = None
    holder_is_local: bool = False
    pending: str | None = None
    pending_is_local: bool = False
    pending_seconds: float | None = None
    expires_in: float | None = None

    @property
    def free(self) -> bool:
        return self.holder is None


class LeaseManager:
    """Gestor del mando unico, seguro dentro de un solo proceso.

    ``timeout_s``: silencio maximo del titular antes de perder el mando.
    ``preempt_s``: margen que tiene un remoto para ceder el mando al panel.
    """

    def __init__(self, timeout_s: float = 10.0, preempt_s: float = 30.0,
                 clock: Callable[[], float] = time.monotonic):
        if timeout_s <= 0:
            raise ValueError("timeout_s debe ser positivo")
        if preempt_s < 0:
            raise ValueError("preempt_s no puede ser negativo")
        self._timeout = float(timeout_s)
        self._preempt = float(preempt_s)
        self._clock = clock
        self._lock = threading.RLock()
        self._holder: str | None = None
        self._holder_local = False
        self._last_seen = 0.0
        self._pending: str | None = None
        self._pending_local = False
        self._pending_deadline = 0.0

    # ------------------------------------------------------------------
    # Operaciones
    # ------------------------------------------------------------------
    @_sincronizado
    def take(self, client_id: str, *, local: bool = False, force: bool = False,
             now: float | None = None) -> TakeResult:
        """Intenta tomar el mando para ``client_id``.

        ``force`` solo lo usa el panel local: preempta al remoto al instante,
        sin esperar el aviso. Un cliente remoto nunca lo activa.
        """
        now = self._now(now)
        self._tick(now)

        if self._holder == client_id:
            self._last_seen = now
            return TakeResult.RENEWED

        if self._holder is None:
            self._grant(client_id, local, now)
            return TakeResult.GRANTED

        if self._holder_local:
            # El panel manda; ni un remoto ni otro panel se lo quitan.
            return TakeResult.REFUSED

        if not local:
            # Ya hay un remoto dentro: solo hay un operador a la vez.
            return TakeResult.REFUSED

        if force:
            self._grant(client_id, True, now)
            return TakeResult.GRANTED

        # Panel local contra titular remoto: preempcion con aviso.
        if self._pending is not None:
            if self._pending == client_id:
                return TakeResult.PENDING
            if self._pending_local:
                # Ya hay otro panel esperando: no se duplica.
                return TakeResult.REFUSED
        self._pending = client_id
        self._pending_local = True
        self._pending_deadline = now + self._preempt
        return TakeResult.PENDING

    @_sincronizado
    def renew(self, client_id: str, now: float | None = None) -> bool:
        """Heartbeat del titular. False si ya no tiene el mando."""
        now = self._now(now)
        self._tick(now)
        if self._holder != client_id:
            return False
        self._last_seen = now
        return True

    @_sincronizado
    def release(self, client_id: str, now: float | None = None) -> bool:
        """Suelta el mando. Si hay una preempcion esperando, se aplica ya."""
        now = self._now(now)
        self._tick(now)
        if self._holder != client_id:
            return False
        self._drop_holder(now)
        return True

    @_sincronizado
    def can_control(self, client_id: str, now: float | None = None) -> bool:
        """True solo si ``client_id`` es el titular vigente."""
        now = self._now(now)
        self._tick(now)
        return self._holder == client_id

    @_sincronizado
    def status(self, now: float | None = None) -> LeaseStatus:
        """Estado actual, aplicando caducidades pendientes."""
        now = self._now(now)
        self._tick(now)
        pending_seconds = None
        if self._pending is not None:
            pending_seconds = max(0.0, self._pending_deadline - now)
        expires_in = None
        if self._holder is not None:
            expires_in = max(0.0, self._timeout - (now - self._last_seen))
        return LeaseStatus(
            holder=self._holder,
            holder_is_local=self._holder_local,
            pending=self._pending,
            pending_is_local=self._pending_local,
            pending_seconds=pending_seconds,
            expires_in=expires_in,
        )

    # ------------------------------------------------------------------
    # Interno
    # ------------------------------------------------------------------
    def _now(self, now: float | None) -> float:
        return self._clock() if now is None else now

    def _tick(self, now: float) -> None:
        if (self._holder is not None
                and now - self._last_seen > self._timeout):
            self._drop_holder(now)
        if (self._pending is not None
                and now >= self._pending_deadline):
            self._grant(self._pending, self._pending_local, now)

    def _grant(self, client_id: str, local: bool, now: float) -> None:
        self._holder = client_id
        self._holder_local = local
        self._last_seen = now
        self._pending = None
        self._pending_local = False
        self._pending_deadline = 0.0

    def _drop_holder(self, now: float) -> None:
        self._holder = None
        self._holder_local = False
        self._last_seen = 0.0
        if self._pending is not None:
            self._grant(self._pending, self._pending_local, now)
