"""Capa de abstraccion PLC y perfiles Modbus.

Los imports publicos se mantienen aqui para que el resto de la aplicacion
siga usando ``from hmi.comms.plc_adapter import ...``.
"""

from __future__ import annotations

from hmi.comms.plc_adapter.base import PLCAdapter
from hmi.comms.plc_adapter.modbus_tcp import ModbusTCPAdapter
from hmi.comms.plc_adapter.profile import (
    COIL_TYPES,
    REGISTER_TYPES,
    TAG_TYPES,
    PLCProfile,
    ProfileError,
    TagInfo,
)

__all__ = [
    "COIL_TYPES",
    "PLCAdapter",
    "PLCProfile",
    "ProfileError",
    "REGISTER_TYPES",
    "TAG_TYPES",
    "ModbusTCPAdapter",
    "TagInfo",
]
