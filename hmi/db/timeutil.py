"""Utilidades de tiempo para la base de datos (siempre UTC, ISO 8601)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def utc_now() -> str:
    """Instante actual en UTC, ordenable lexicograficamente."""
    return _iso(datetime.now(timezone.utc))


def utc_iso(momento: datetime) -> str:
    """Normaliza un datetime a UTC ISO 8601."""
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return _iso(momento.astimezone(timezone.utc))


def days_ago(days: float, now: datetime | None = None) -> str:
    """ISO 8601 de hace ``days`` dias (para purgas)."""
    ahora = now or datetime.now(timezone.utc)
    return utc_iso(ahora - timedelta(days=days))


def _iso(momento: datetime) -> str:
    return momento.isoformat(timespec="milliseconds").replace("+00:00", "Z")
