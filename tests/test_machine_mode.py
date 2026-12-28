"""Test del MachineModeController (modo, hold y gating de DEBUG)."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.logic import tags  # noqa: E402
from hmi.logic.commands import CommandRouter  # noqa: E402
from hmi.logic.machine_mode import MachineModeController  # noqa: E402
from PySide6.QtCore import QCoreApplication  # noqa: E402


def main() -> int:
    app = QCoreApplication.instance() or QCoreApplication(sys.argv)

    clock = [0.0]
    writes: list[tuple[str, object]] = []
    commands = CommandRouter(lambda tag, value: writes.append((tag, value)))
    ctrl = MachineModeController(commands, now=lambda: clock[0])

    states = []
    modes = []
    ctrl.state_changed.connect(states.append)
    ctrl.mode_changed.connect(modes.append)

    ctrl.set_connected(True)
    assert (tags.MODE_MANUAL, False) in writes, "al conectar arranca en AUTOMATICO"
    assert (tags.MODE_AUTO, True) in writes

    ctrl.update_data({tags.MACHINE_STATE: 4, tags.MODE_MANUAL: True,
                      tags.PASO_ALAMBRE: 0, tags.PASO_PINZA: 0})
    assert states[-1].is_manual is True
    assert states[-1].in_reset is True

    # MACHINE_STATE=2 manda sobre el holding solicitado: manual no efectivo
    ctrl.update_data({tags.MACHINE_STATE: 2, tags.MODE_MANUAL: True,
                      tags.PASO_ALAMBRE: 10, tags.PASO_PINZA: 0,
                      tags.S4_CONTINUOUS: True})
    assert states[-1].is_manual is False
    assert states[-1].in_reset is False
    assert states[-1].debug_enabled is False
    assert "AUTOMATIC" in modes

    ctrl.update_data({tags.MODE_MANUAL: False, tags.PASO_ALAMBRE: 10,
                      tags.PASO_PINZA: 0, tags.PASO_SUB3: 330,
                      tags.MODE_STEP: True, tags.MODE_DEBUG: True})
    assert states[-1].step_mode is True
    assert states[-1].debug is True
    assert states[-1].in_reset is False

    # request_mode aplica hold: ignora el PLC durante HOLD_SECONDS
    clock[0] = 1.0
    ctrl.request_mode("MANUAL")
    assert (tags.MODE_MANUAL, True) in writes
    assert states[-1].is_manual is True
    assert ctrl.current_mode == "MANUAL"

    clock[0] = 1.1
    ctrl.update_data({tags.MODE_MANUAL: False, tags.PASO_ALAMBRE: 10,
                      tags.PASO_PINZA: 0})
    assert states[-1].is_manual is True, "el hold debe ignorar datos del PLC"

    clock[0] = 2.0
    ctrl.update_data({tags.MODE_MANUAL: False, tags.PASO_ALAMBRE: 10,
                      tags.PASO_PINZA: 0})
    assert states[-1].is_manual is False, "tras el hold debe sincronizar"

    print("[OK] hold y sincronizacion de modo")
    print("TEST MACHINE MODE PASADO CORRECTAMENTE")
    del app
    return 0


if __name__ == "__main__":
    sys.exit(main())
