"""Perfil de PLC: tags simbolicos y su direccion Modbus."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

TAG_TYPES = {
    "coil": "coils",
    "discrete_input": "discrete_inputs",
    "holding_register": "holding_registers",
    "input_register": "input_registers",
}

COIL_TYPES = {"coil", "discrete_input"}
REGISTER_TYPES = {"holding_register", "input_register"}


class ProfileError(ValueError):
    """Perfil PLC invalido o incompleto."""


@dataclass
class TagInfo:
    name: str
    modbus_type: str  # coil, discrete_input, holding_register, input_register
    address: int
    description: str = ""

    @property
    def pymodbus_group(self) -> str:
        return TAG_TYPES[self.modbus_type]

    @property
    def is_coil(self) -> bool:
        return self.modbus_type in COIL_TYPES

    @property
    def is_register(self) -> bool:
        return self.modbus_type in REGISTER_TYPES


@dataclass
class PLCProfile:
    name: str
    description: str
    notes: str
    tags: dict[str, TagInfo] = field(default_factory=dict)

    @classmethod
    def from_json(cls, path: str | Path) -> PLCProfile:
        path = Path(path)
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        raw_tags = raw.get("tags", {})
        if not isinstance(raw_tags, dict):
            raise ProfileError(f"{path.name}: 'tags' debe ser un objeto JSON")

        tags: dict[str, TagInfo] = {}
        for tag_name, tag_def in raw_tags.items():
            if not isinstance(tag_def, dict):
                raise ProfileError(f"{path.name}: tag '{tag_name}' no es un objeto")
            modbus_type = tag_def.get("type")
            if modbus_type not in TAG_TYPES:
                raise ProfileError(
                    f"{path.name}: tag '{tag_name}' tiene tipo invalido "
                    f"'{modbus_type}' (validos: {', '.join(TAG_TYPES)})")
            address = tag_def.get("address")
            if not isinstance(address, int) or isinstance(address, bool) or address < 0:
                raise ProfileError(
                    f"{path.name}: tag '{tag_name}' tiene direccion invalida "
                    f"'{address}'")
            tags[tag_name] = TagInfo(
                name=tag_name,
                modbus_type=modbus_type,
                address=address,
                description=tag_def.get("description", ""),
            )

        if not tags:
            raise ProfileError(f"{path.name}: el perfil no tiene tags")

        return cls(
            name=raw.get("name", path.stem),
            description=raw.get("description", ""),
            notes=raw.get("notes", ""),
            tags=tags,
        )

    def get_tag(self, name: str) -> TagInfo:
        if name not in self.tags:
            raise KeyError(f"Tag '{name}' no existe en perfil '{self.name}'. "
                           f"Tags disponibles: {list(self.tags.keys())}")
        return self.tags[name]

    def validate_required(self, required: dict[str, str | None] | set[str]) -> list[str]:
        """Devuelve una lista de problemas; vacia si todo esta correcto.

        ``required`` puede ser ``{tag: tipo_esperado}`` o un set de nombres.
        """
        problems: list[str] = []
        items: dict[str, str | None]
        if isinstance(required, set):
            items = {name: None for name in required}
        else:
            items = required
        for name, expected_type in items.items():
            tag = self.tags.get(name)
            if tag is None:
                problems.append(f"falta el tag '{name}'")
            elif expected_type is not None and tag.modbus_type != expected_type:
                problems.append(
                    f"tag '{name}' es {tag.modbus_type}, se esperaba {expected_type}")
        return problems

    def tags_of_type(self, modbus_type: str) -> list[TagInfo]:
        return [tag for tag in self.tags.values() if tag.modbus_type == modbus_type]

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "notes": self.notes,
            "tags": {
                name: {
                    "type": tag.modbus_type,
                    "address": tag.address,
                    "description": tag.description,
                }
                for name, tag in self.tags.items()
            },
        }
