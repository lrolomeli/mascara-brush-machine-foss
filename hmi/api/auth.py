"""Autenticacion por PIN y sesiones firmadas, sin dependencias extra.

El PIN nunca se guarda en claro: se almacena el hash PBKDF2 en
``config/app_config.local.json`` (gitignored). Las sesiones son cookies
firmadas con HMAC; no hay estado de sesion en el servidor salvo el
limitador de intentos fallidos.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from dataclasses import dataclass

ITERACIONES_PBKDF2 = 260_000
COOKIE_SESION = "ma1_session"
ALGORITMO = "pbkdf2_sha256"

# PIN de fabrica hasta que el operario configure otro con --set-pin.
DEFAULT_OPERATOR_PIN = "0000"
_default_pin_hash: str | None = None


@dataclass(frozen=True)
class AuthConfig:
    """Configuracion de acceso al mando."""

    operator_pin_hash: str | None = None
    secret: str = ""
    session_hours: float = 12.0
    max_attempts: int = 5
    lockout_seconds: float = 300.0
    using_default_pin: bool = False


def default_operator_pin_hash() -> str:
    """Hash del PIN por defecto, generado una vez por proceso."""
    global _default_pin_hash
    if _default_pin_hash is None:
        _default_pin_hash = hash_pin(DEFAULT_OPERATOR_PIN)
    return _default_pin_hash


def auth_from_config(cfg: dict) -> AuthConfig:
    """Extrae ``AuthConfig`` del ``app_config`` efectivo.

    Si no hay PIN guardado se usa el PIN de fabrica ``0000``.
    """
    auth = cfg.get("auth", {})
    guardado = auth.get("operator_pin_hash")
    using_default = not guardado
    return AuthConfig(
        operator_pin_hash=guardado or default_operator_pin_hash(),
        secret=str(auth.get("secret", "")),
        session_hours=float(auth.get("session_hours", 12)),
        max_attempts=int(auth.get("max_attempts", 5)),
        lockout_seconds=float(auth.get("lockout_seconds", 300)),
        using_default_pin=using_default,
    )


def hash_pin(pin: str, iterations: int = ITERACIONES_PBKDF2) -> str:
    """Devuelve el hash a guardar en configuracion."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iterations)
    return f"{ALGORITMO}${iterations}${salt.hex()}${digest.hex()}"


def verify_pin(pin: str, stored: str | None) -> bool:
    """Comprueba un PIN contra el hash guardado (tiempo constante)."""
    if not stored:
        return False
    try:
        algoritmo, iteraciones, salt_hex, digest_hex = stored.split("$")
        if algoritmo != ALGORITMO:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", pin.encode("utf-8"), bytes.fromhex(salt_hex),
            int(iteraciones))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (TypeError, ValueError):
        return False


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class SessionSigner:
    """Emite y valida tokens de sesion firmados con HMAC-SHA256."""

    def __init__(self, secret: str, ttl_s: float):
        if not secret:
            raise ValueError("secret vacio")
        self._secret = secret.encode("utf-8")
        self._ttl_s = float(ttl_s)

    def issue(self, client_id: str, role: str = "operator",
              now: float | None = None) -> str:
        payload = {
            "sub": client_id,
            "role": role,
            "exp": (time.time() if now is None else now) + self._ttl_s,
        }
        cuerpo = _b64(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        firma = hmac.new(self._secret, cuerpo.encode("ascii"),
                         hashlib.sha256).hexdigest()
        return f"{cuerpo}.{firma}"

    def verify(self, token: str | None,
               now: float | None = None) -> dict | None:
        if not token or "." not in token:
            return None
        cuerpo, firma = token.split(".", 1)
        esperada = hmac.new(self._secret, cuerpo.encode("ascii"),
                            hashlib.sha256).hexdigest()
        if not hmac.compare_digest(firma, esperada):
            return None
        try:
            payload = json.loads(_unb64(cuerpo))
        except (ValueError, TypeError):
            return None
        ahora = time.time() if now is None else now
        if not isinstance(payload, dict) or payload.get("exp", 0) < ahora:
            return None
        return payload


class LoginLimiter:
    """Bloqueo temporal por IP tras varios PIN incorrectos."""

    def __init__(self, max_attempts: int = 5, lockout_s: float = 300.0,
                 clock=time.monotonic):
        self._max = max(1, int(max_attempts))
        self._lockout = float(lockout_s)
        self._clock = clock
        self._lock = threading.Lock()
        self._estado: dict[str, tuple[int, float]] = {}

    def blocked_for(self, key: str) -> float:
        """Segundos que quedan de bloqueo (0 si puede intentarlo)."""
        with self._lock:
            fallos, hasta = self._estado.get(key, (0, 0.0))
            if fallos < self._max:
                return 0.0
            restante = hasta - self._clock()
            if restante <= 0:
                self._estado.pop(key, None)
                return 0.0
            return restante

    def fail(self, key: str) -> None:
        with self._lock:
            fallos, _ = self._estado.get(key, (0, 0.0))
            fallos += 1
            hasta = self._clock() + self._lockout if fallos >= self._max else 0.0
            self._estado[key] = (fallos, hasta)

    def reset(self, key: str) -> None:
        with self._lock:
            self._estado.pop(key, None)
