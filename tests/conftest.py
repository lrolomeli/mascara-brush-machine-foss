"""Configuracion comun de pytest.

Las pruebas de hardware necesitan un PLC fisico y se ejecutan a mano, no en CI.
"""
from __future__ import annotations

collect_ignore = [
    "test_io_hardware.py",
    "test_servo_hardware.py",
    "test_servo_sweep.py",
]
