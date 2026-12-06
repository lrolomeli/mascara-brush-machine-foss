"""Tests de la consola headless del nucleo (``python -m hmi.core``)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from hmi.core.__main__ import (
    DEFAULT_MACHINE,
    DEFAULT_PROFILE,
    _resumen,
    build_parser,
    main,
)
from hmi.core.state import MachineSnapshot

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_argumentos_por_defecto():
    args = build_parser().parse_args([])

    assert Path(args.profile) == DEFAULT_PROFILE
    assert Path(args.machine) == DEFAULT_MACHINE
    assert DEFAULT_PROFILE.exists()
    assert DEFAULT_MACHINE.exists()
    assert args.host == "192.168.0.252"
    assert args.port == 502
    assert args.once is False


def test_help_sale_cero():
    resultado = subprocess.run(
        [sys.executable, "-m", "hmi.core", "--help"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert resultado.returncode == 0
    assert "--profile" in resultado.stdout


def test_resumen_incluye_pasos_y_alarmas():
    snapshot = MachineSnapshot(step_wire=4, step_grip=2)

    texto = _resumen(snapshot)

    assert "modo=MANUAL" in texto
    assert "pasos=4/2" in texto
    assert "alarmas=0" in texto


def test_once_sin_plc_devuelve_error():
    # Puerto cerrado: no debe colgarse y debe informar del fallo.
    codigo = main([
        "--host", "127.0.0.1",
        "--port", "59999",
        "--once",
        "--timeout-ms", "200",
        "--reconnect-ms", "50",
    ])

    assert codigo == 1
