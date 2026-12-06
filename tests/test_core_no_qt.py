"""Garantiza que el nucleo se pueda usar sin Qt (servicio web, CLI, CI)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[1] / "hmi" / "core"
PROJECT_ROOT = CORE_DIR.parents[1]

PATRON_IMPORT = re.compile(
    r"^\s*(?:from|import)\s+(PySide6|PyQt5|PyQt6)\b", re.MULTILINE)


def test_fuentes_del_nucleo_no_importan_qt():
    for path in sorted(CORE_DIR.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        match = PATRON_IMPORT.search(source)
        assert match is None, f"{path.name} importa {match.group(1)}"


def test_el_nucleo_se_importa_sin_cargar_qt():
    codigo = (
        "import sys; import hmi.core; "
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
