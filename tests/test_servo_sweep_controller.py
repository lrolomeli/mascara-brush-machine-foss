"""Test del ServoSweepController (maquina de estados) sin UI ni PLC."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from hmi.logic.commands import CommandRouter  # noqa: E402
from hmi.logic.servo_sweep import ServoSweepController  # noqa: E402


def main() -> int:
    app = QCoreApplication.instance() or QCoreApplication(sys.argv)

    writes: list[tuple[str, object]] = []
    commands = CommandRouter(lambda tag, value: writes.append((tag, value)))
    ctrl = ServoSweepController(commands)

    rows = []
    statuses = []
    running = []
    ctrl.row_recorded.connect(rows.append)
    ctrl.status_changed.connect(statuses.append)
    ctrl.running_changed.connect(running.append)

    ctrl.update_position(0)
    ctrl.start([1000, 2000], 100, 50)

    guard = 0
    while ctrl.is_running() and guard < 200:
        ctrl.update_position(guard * 10)
        ctrl.step()
        guard += 1

    assert len(rows) == 2, f"esperaba 2 filas, hay {len(rows)}"
    assert rows[0].maxf == 1000 and rows[1].maxf == 2000
    assert running[0] is True and running[-1] is False
    assert statuses[-1] == "Barrido finalizado."
    assert guard == 14, f"pasos inesperados: {guard}"

    print("[OK] barrido: 2 frecuencias, 2 filas, finaliza")
    print("TEST SERVO SWEEP CONTROLLER PASADO CORRECTAMENTE")
    del app
    return 0


if __name__ == "__main__":
    sys.exit(main())
