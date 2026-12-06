"""Wrapper del simulador Modbus TCP.

La implementacion vive en ``tests/simulator/`` para mantener el archivo de
entrada pequeno. Uso: ``python tests/run_simulator.py [ip] [puerto] [perfil]``.
"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.simulator.cli import main  # noqa: E402
from tests.simulator.plant import SimulatedPLC, load_tags  # noqa: E402

__all__ = ["SimulatedPLC", "load_tags", "main"]


if __name__ == "__main__":
    sys.exit(main())
