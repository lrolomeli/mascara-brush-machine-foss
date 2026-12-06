"""La web no puede inventar colores: debe usar los tokens del tema Qt."""

from __future__ import annotations

import re
from pathlib import Path

from hmi.ui.theme import tokens

CSS = Path(__file__).resolve().parents[1] / "hmi" / "web" / "static" / "style.css"

ESPERADOS = {
    "bg": tokens.BG,
    "surface": tokens.SURFACE,
    "surface-alt": tokens.SURFACE_ALT,
    "surface-hover": tokens.SURFACE_HOVER,
    "border": tokens.BORDER,
    "border-strong": tokens.BORDER_STRONG,
    "text": tokens.TEXT,
    "muted": tokens.MUTED,
    "disabled": tokens.DISABLED,
    "accent": tokens.ACCENT,
    "accent-hover": tokens.ACCENT_HOVER,
    "accent-pressed": tokens.ACCENT_PRESSED,
    "accent-soft": tokens.ACCENT_SOFT,
    "success": tokens.SUCCESS,
    "success-soft": tokens.SUCCESS_SOFT,
    "warning": tokens.WARNING,
    "warning-soft": tokens.WARNING_SOFT,
    "danger": tokens.DANGER,
    "danger-strong": tokens.DANGER_STRONG,
    "danger-pressed": tokens.DANGER_PRESSED,
    "danger-soft": tokens.DANGER_SOFT,
}


def _variables_css() -> dict[str, str]:
    fuente = CSS.read_text(encoding="utf-8")
    bloque = re.search(r":root\s*\{(.*?)\}", fuente, re.S)
    assert bloque is not None, "style.css no tiene bloque :root"
    return {
        nombre: valor.strip()
        for nombre, valor in re.findall(r"--([a-z-]+):\s*([^;]+);", bloque.group(1))
    }


def test_css_replica_los_tokens_del_tema():
    variables = _variables_css()

    for nombre, valor in ESPERADOS.items():
        assert variables.get(nombre) == valor, f"--{nombre} no coincide con tokens.py"
