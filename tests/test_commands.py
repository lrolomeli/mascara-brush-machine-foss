"""Test del CommandRouter: intenciones -> tags correctos."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from hmi.logic import tags  # noqa: E402
from hmi.logic.commands import CommandRouter  # noqa: E402


def main() -> int:
    writes: list[tuple[str, object]] = []
    cmd = CommandRouter(lambda tag, value: writes.append((tag, value)))

    cmd.start()
    cmd.cycle_stop()
    cmd.reset()
    cmd.step()
    cmd.set_output(tags.OUTPUTS[0][0], True)
    cmd.clear_outputs()
    cmd.set_mode(True)
    cmd.set_continuous(True)
    cmd.set_step(True)
    cmd.set_debug(True)
    cmd.servo_jog("fwd", True)
    cmd.servo_jog("rev", True)
    cmd.servo_speed(1200)
    cmd.servo_target(500)
    cmd.servo_enable(True)
    cmd.servo_home()
    cmd.servo_move_to(1234)
    cmd.servo_reset_fault()
    cmd.servo_reset_state()
    cmd.apply_servo_params(500, 200, 10000, 4000, 1, 1)

    def has(tag: str, value: object) -> bool:
        return (tag, value) in writes

    assert has(tags.CMD_START, True)
    assert has(tags.CMD_CYCLE_STOP, True)
    assert has(tags.CMD_PAUSE, True)
    assert has(tags.BTN_STEP, True)
    assert has(tags.MODE_AUTO, False) and has(tags.MODE_MANUAL, True)
    assert has(tags.S4_CONTINUOUS, True)
    assert has(tags.MODE_STEP, True)
    assert has(tags.MODE_DEBUG, True)
    assert has(tags.SERVO_JOG_FWD, True) and has(tags.SERVO_JOG_REV, True)
    assert has(tags.SERVO_SPEED, 1200) and has(tags.SERVO_POS_TARGET, 500)
    assert has(tags.CMD_ENABLE, True)
    assert has(tags.CMD_HOME, True)
    assert has(tags.CMD_MOVE, True)
    assert has(tags.SERVO_POS_LO, 1234 & 0xFFFF)
    assert has(tags.SERVO_POS_HI, (1234 >> 16) & 0xFFFF)
    assert has(tags.CMD_RESET_FAULT, True)
    assert has(tags.SERVO_MINF, 500) and has(tags.SERVO_TIME, 200)
    assert has(tags.SERVO_MAXF_LO, 10000 & 0xFFFF)
    assert has(tags.SERVO_MAXF_HI, (10000 >> 16) & 0xFFFF)
    assert has(tags.SERVO_DIRC, 1) and has(tags.SERVO_MODE, 1)
    assert has(tags.OUTPUTS[0][0], True)
    for tag, _ in tags.OUTPUTS:
        assert has(tag, False), f"clear_outputs no escribio {tag}=False"

    print("[OK] intenciones -> tags correctos")
    print("TEST COMMANDS PASADO CORRECTAMENTE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
