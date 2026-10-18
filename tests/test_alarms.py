"""Test del AlarmController (timestamps estables y transiciones)."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from hmi.logic import tags  # noqa: E402
from hmi.logic.alarms import AlarmController  # noqa: E402


def main() -> int:
    app = QCoreApplication.instance() or QCoreApplication(sys.argv)

    clock = [0]
    ctrl = AlarmController(clock=lambda: f"T{clock[0]}")
    events = []
    ctrl.alarms_changed.connect(lambda alarms: events.append(list(alarms)))

    ctrl.update_data({tags.H3: True})
    assert len(events) == 1
    assert events[-1][0]["name"] == "Falta Nylon Alarma"
    assert events[-1][0]["timestamp"] == "T0"

    clock[0] = 1
    ctrl.update_data({tags.H3: True})
    assert len(events) == 1, "sin cambios no debe reemitir"

    clock[0] = 2
    ctrl.update_data({tags.H3: False})
    assert events[-1] == []

    clock[0] = 3
    ctrl.update_data({tags.H8: True})
    assert events[-1][0]["name"] == "Alarma Presion Baja"
    assert events[-1][0]["timestamp"] == "T3"

    print("[OK] timestamps estables y transiciones de alarma")
    print("TEST ALARMS PASADO CORRECTAMENTE")
    del app
    return 0


if __name__ == "__main__":
    sys.exit(main())
