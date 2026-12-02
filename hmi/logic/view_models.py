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


@dataclass
class SweepRow:
    maxf: int
    pos_ini: int
    d_fwd: int
    d_rev: int
    retorno: int
    ratio: float
    estado: str
    revisar: bool


@dataclass
class MachineMode:
    is_manual: bool = True
    in_reset: bool = True
    continuous: bool = False
    debug_enabled: bool = True
