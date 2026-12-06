"""Garantiza que el nucleo y la persistencia se puedan usar sin Qt."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DIRECTORIOS = (
    PROJECT_ROOT / "hmi" / "core",
    PROJECT_ROOT / "hmi" / "db",
)

PATRON_IMPORT = re.compile(
    r"^\s*(?:from|import)\s+(PySide6|PyQt5|PyQt6)\b", re.MULTILINE)


def test_fuentes_sin_qt():
    for directorio in DIRECTORIOS:
        for path in sorted(directorio.glob("*.py")):
            source = path.read_text(encoding="utf-8")
            match = PATRON_IMPORT.search(source)
            assert match is None, f"{path.name} importa {match.group(1)}"


def test_se_importan_sin_cargar_qt():
    codigo = (
        "import sys; import hmi.core, hmi.db; "
        "assert not any(m.startswith(('PySide6', 'PyQt')) for m in sys.modules), "
        "'el nucleo ha cargado Qt'"
    )
    resultado = subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert resultado.returncode == 0, resultado.stderr
