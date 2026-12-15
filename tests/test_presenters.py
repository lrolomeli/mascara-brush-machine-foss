"""Test de los presentadores (dict crudo -> view models)."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.logic import presenters, tags  # noqa: E402
from hmi.logic.encoding import split_dint  # noqa: E402
from hmi.logic.machine import MachineModel  # noqa: E402

MACHINE = MachineModel.from_json(
    PROJECT_ROOT / "config" / "machines" / "ma1.json")


def main() -> int:
    lo, hi = split_dint(123456)
    data = {
        "B1": True,
        "CMD_Y3": True,
        "Y3": True,
        tags.PASO_ALAMBRE: 20,
        tags.PASO_PINZA: 30,
        tags.PASO_SUB3: 40,
        tags.SUB_ID: 3,
        tags.SERVO_POSACT_LO: lo,
        tags.SERVO_POSACT_HI: hi,
        tags.SERVO_POS_LO: 50,
        tags.SERVO_POS_HI: 0,
        tags.SERVO_ACTUAL_SPEED: 500,
        tags.SERVO_TORQUE: 12,
        tags.IN_POSITION: True,
        tags.SERVO_ENABLE: True,
        tags.SERVO_STATUS: 9,
        tags.SERVO_FAULT: True,
        tags.SERVO_NOT_HOMED: 0,
        tags.SERVO_DISABLED: 1,
    }

    pasos = presenters.steps_state(data)
    assert (pasos.wire, pasos.grip, pasos.sub3) == (20, 30, 40)
    assert pasos.sub_id == 3

    sensors = presenters.sensors_state(data, MACHINE.sensor_items)
    by_tag = {item.tag: item for item in sensors}
    assert by_tag["B1"].on is True
    assert by_tag["B2"].on is False

    outputs = presenters.outputs_state(data, MACHINE.outputs)
    assert {o.tag: o.on for o in outputs}["CMD_Y3"] is True
    assert {o.tag: o.actual for o in outputs}["CMD_Y3"] is True

    status = presenters.servo_status(data)
    assert status.position == 123456
    assert status.target == 50
    assert status.speed == 500 and status.torque == 12

    test_status = presenters.servo_test_status(data)
    assert test_status.position == 123456
    assert test_status.in_position is True and test_status.enable is True
    assert test_status.status == 9
    assert test_status.fault is True
    assert test_status.homed is True
    assert test_status.disabled is True

    print("[OK] presentadores dict -> view models")
    print("TEST PRESENTERS PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
