"""Funciones puras que convierten el dict crudo del PLC en view models."""

from __future__ import annotations

from hmi.logic import tags
from hmi.logic.encoding import join_dint
from hmi.logic.machine import OutputDef
from hmi.logic.view_models import (
    OutputItem,
    SensorItem,
    ServoStatus,
    ServoTestStatus,
    StepsState,
)


def _read_dint(data: dict, lo_tag: str, hi_tag: str,
               fallback_tag: str) -> int:
    lo = data.get(lo_tag)
    hi = data.get(hi_tag)
    if lo is not None and hi is not None:
        return join_dint(int(lo), int(hi))
    return int(data.get(fallback_tag, 0))


def steps_state(data: dict) -> StepsState:
    return StepsState(
        wire=int(data.get(tags.PASO_ALAMBRE, 0)),
        grip=int(data.get(tags.PASO_PINZA, 0)),
        sub3=int(data.get(tags.PASO_SUB3, 0)),
        sub_id=int(data.get(tags.SUB_ID, 0)),
    )


def sensors_state(data: dict,
                  sensors: list[tuple[str, str]]) -> list[SensorItem]:
    return [
        SensorItem(tag=tag, label=label, on=bool(data.get(tag, False)))
        for tag, label in sensors
    ]


def outputs_state(data: dict,
                  outputs: list[OutputDef]) -> list[OutputItem]:
    return [
        OutputItem(
            tag=output.command,
            label=output.label,
            on=bool(data.get(output.command, False)),
            actual=bool(data.get(output.feedback, False)) if output.feedback else False,
            actual_tag=output.feedback,
        )
        for output in outputs
    ]


def servo_status(data: dict) -> ServoStatus:
    return ServoStatus(
        position=_read_dint(data, tags.SERVO_POSACT_LO, tags.SERVO_POSACT_HI,
                            tags.SERVO_POS_ACTUAL),
        target=_read_dint(data, tags.SERVO_POS_LO, tags.SERVO_POS_HI,
                          tags.SERVO_POS_TARGET),
        speed=int(data.get(tags.SERVO_ACTUAL_SPEED, 0)),
        torque=int(data.get(tags.SERVO_TORQUE, 0)),
    )


def servo_test_status(data: dict) -> ServoTestStatus:
    return ServoTestStatus(
        position=_read_dint(data, tags.SERVO_POSACT_LO, tags.SERVO_POSACT_HI,
                            tags.SERVO_POS_ACTUAL),
        in_position=bool(data.get(tags.IN_POSITION, False)),
        home=bool(data.get(tags.HOME_SENSOR, False)),
        direction=bool(data.get(tags.SERVO_DIR, False)),
        enable=bool(data.get(tags.SERVO_ENABLE, False)),
        status=int(data.get(tags.SERVO_STATUS, 0)),
        fault=bool(data.get(tags.SERVO_FAULT, False)),
        homed=not bool(data.get(tags.SERVO_NOT_HOMED, True)),
        disabled=bool(int(data.get(tags.SERVO_DISABLED, 0) or 0)),
    )
