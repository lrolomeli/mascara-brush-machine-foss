"""Interfaz abstracta de comunicacion con PLC."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path

from hmi.comms.plc_adapter.profile import PLCProfile, TagInfo

logger = logging.getLogger(__name__)


class PLCAdapter(ABC):
    """Interfaz abstracta para comunicacion con PLC."""

    def __init__(self, profile: PLCProfile):
        self._profile = profile

    @property
    def profile(self) -> PLCProfile:
        return self._profile

    def load_profile(self, path: str | Path) -> None:
        self._profile = PLCProfile.from_json(path)
        logger.info("Perfil PLC cargado: %s", self._profile.name)

    def get_tag_info(self, name: str) -> TagInfo:
        return self._profile.get_tag(name)

    @abstractmethod
    def connect(self) -> bool:
        ...

    @abstractmethod
    def disconnect(self) -> None:
        ...

    @abstractmethod
    def is_connected(self) -> bool:
        ...

    @abstractmethod
    def read_coils(self, names: list[str]) -> dict[str, bool]:
        ...

    @abstractmethod
    def read_discrete_inputs(self, names: list[str]) -> dict[str, bool]:
        ...

    @abstractmethod
    def read_holding_registers(self, names: list[str]) -> dict[str, int]:
        ...

    @abstractmethod
    def read_input_registers(self, names: list[str]) -> dict[str, int]:
        ...

    @abstractmethod
    def write_coil(self, name: str, value: bool) -> bool:
        ...

    @abstractmethod
    def write_register(self, name: str, value: int) -> bool:
        ...

    def read_tag(self, name: str) -> bool | int:
        tag = self._profile.get_tag(name)
        if tag.modbus_type == "coil":
            return self.read_coils([name]).get(name, False)
        if tag.modbus_type == "discrete_input":
            return self.read_discrete_inputs([name]).get(name, False)
        if tag.modbus_type == "input_register":
            return self.read_input_registers([name]).get(name, 0)
        return self.read_holding_registers([name]).get(name, 0)

    def write_tag(self, name: str, value: bool | int) -> bool:
        tag = self._profile.get_tag(name)
        if tag.modbus_type == "coil":
            return self.write_coil(name, bool(value))
        # Los input registers son de solo lectura en Modbus.
        if tag.modbus_type != "holding_register":
            return False
        return self.write_register(name, int(value))

    def read_tags(self, names: list[str]) -> dict[str, bool | int]:
        """Lee solo los tags indicados, agrupados por tipo Modbus."""
        grupos: dict[str, list[str]] = {
            "coil": [],
            "discrete_input": [],
            "holding_register": [],
            "input_register": [],
        }
        for name in names:
            tag = self._profile.tags.get(name)
            if tag is None:
                logger.warning("Tag '%s' no existe en el perfil; se ignora", name)
                continue
            grupos.setdefault(tag.modbus_type, []).append(name)

        data: dict[str, bool | int] = {}
        if grupos["coil"]:
            data.update(self.read_coils(grupos["coil"]))
        if grupos["discrete_input"]:
            data.update(self.read_discrete_inputs(grupos["discrete_input"]))
        if grupos["holding_register"]:
            data.update(self.read_holding_registers(grupos["holding_register"]))
        if grupos["input_register"]:
            data.update(self.read_input_registers(grupos["input_register"]))
        return data

    def read_all_inputs(self) -> dict[str, bool | int]:
        """Lee todos los tags del PLC en un solo ciclo (optimizado)."""
        data: dict[str, bool | int] = {}

        coils = [n for n, t in self._profile.tags.items() if t.modbus_type == "coil"]
        data.update(self.read_coils(coils))

        di = [n for n, t in self._profile.tags.items()
              if t.modbus_type == "discrete_input"]
        data.update(self.read_discrete_inputs(di))

        hr = [n for n, t in self._profile.tags.items()
              if t.modbus_type == "holding_register"]
        data.update(self.read_holding_registers(hr))

        ir = [n for n, t in self._profile.tags.items()
              if t.modbus_type == "input_register"]
        data.update(self.read_input_registers(ir))

        return data
