"""Modelos de vista: estado ya interpretado que consumen las vistas."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SensorItem:
    tag: str
    label: str
    on: bool = False


@dataclass
class OutputItem:
    tag: str
    label: str
    on: bool = False
    actual: bool = False
    actual_tag: str = ""


@dataclass
class ServoStatus:
    position: int = 0
    target: int = 0
    speed: int = 0
    torque: int = 0


@dataclass
class ServoTestStatus:
    position: int = 0
    in_position: bool = False
    home: bool = False
    direction: bool = False
    enable: bool = False
    status: int = 0
    fault: bool = False
    homed: bool = False
    disabled: bool = False


@dataclass
class MachineMode:
    is_manual: bool = True
    in_reset: bool = True
    continuous: bool = False
    debug_enabled: bool = True
    step_mode: bool = False
    debug: bool = False


@dataclass
class StepsState:
    """Pasos actuales de las subrutinas y subrutina activa en debug."""

    wire: int = 0
    grip: int = 0
    sub3: int = 0
    sub_id: int = 0
