"""Modelo de maquina: que elementos tiene y como se presentan.

El perfil PLC dice *donde* esta cada tag; este modelo dice *que* es cada tag
y que partes de la UI se muestran. Asi cambiar de maquina o de PLC no obliga a
tocar el codigo de las vistas.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from hmi.comms.plc_adapter import PLCProfile


class MachineError(ValueError):
    """Modelo de maquina invalido."""


@dataclass(frozen=True)
class SensorDef:
    tag: str
    label: str


@dataclass(frozen=True)
class OutputDef:
    command: str
    feedback: str
    label: str


@dataclass(frozen=True)
class AlarmDef:
    tag: str
    label: str


@dataclass
class MachineModel:
    id: str
    name: str
    plc_profile: str
    capabilities: list[str] = field(default_factory=list)
    tabs: list[str] = field(default_factory=list)
    sensors: list[SensorDef] = field(default_factory=list)
    outputs: list[OutputDef] = field(default_factory=list)
    alarms: list[AlarmDef] = field(default_factory=list)
    diagnostics_presets: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_json(cls, path: str | Path) -> MachineModel:
        path = Path(path)
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        machine_id = raw.get("id")
        if not isinstance(machine_id, str) or not machine_id:
            raise MachineError(f"{path.name}: falta 'id'")

        sensors = cls._parse_sensors(path, raw.get("sensors", []))
        outputs = cls._parse_outputs(path, raw.get("outputs", []))
        alarms = cls._parse_alarms(path, raw.get("alarms", []))
        diagnostics = raw.get("diagnostics", {}) or {}
        presets = diagnostics.get("presets", {}) if isinstance(diagnostics, dict) else {}
        if not isinstance(presets, dict):
            raise MachineError(f"{path.name}: diagnostics.presets debe ser un objeto")

        return cls(
            id=machine_id,
            name=raw.get("name", machine_id),
            plc_profile=raw.get("plc_profile", ""),
            capabilities=list(raw.get("capabilities", [])),
            tabs=list(raw.get("tabs", [])),
            sensors=sensors,
            outputs=outputs,
            alarms=alarms,
            diagnostics_presets={str(k): str(v) for k, v in presets.items()},
        )

    @staticmethod
    def _parse_sensors(path: Path, raw: list) -> list[SensorDef]:
        result = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("tag"):
                raise MachineError(f"{path.name}: sensor invalido: {item!r}")
            result.append(SensorDef(str(item["tag"]), str(item.get("label", item["tag"]))))
        return result

    @staticmethod
    def _parse_outputs(path: Path, raw: list) -> list[OutputDef]:
        result = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("command"):
                raise MachineError(f"{path.name}: salida invalida: {item!r}")
            command = str(item["command"])
            feedback = str(item.get("feedback", command.removeprefix("CMD_")))
            result.append(OutputDef(command, feedback,
                                    str(item.get("label", command))))
        return result

    @staticmethod
    def _parse_alarms(path: Path, raw: list) -> list[AlarmDef]:
        result = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("tag"):
                raise MachineError(f"{path.name}: alarma invalida: {item!r}")
            result.append(AlarmDef(str(item["tag"]), str(item.get("label", item["tag"]))))
        return result

    # ------------------------------------------------------------------
    # Vistas derivadas
    # ------------------------------------------------------------------
    @property
    def sensor_items(self) -> list[tuple[str, str]]:
        return [(sensor.tag, sensor.label) for sensor in self.sensors]

    @property
    def output_items(self) -> list[tuple[str, str]]:
        return [(output.command, output.label) for output in self.outputs]

    @property
    def alarm_items(self) -> list[tuple[str, str]]:
        return [(alarm.tag, alarm.label) for alarm in self.alarms]

    @property
    def output_commands(self) -> list[str]:
        return [output.command for output in self.outputs]

    def has_capability(self, name: str) -> bool:
        return name in self.capabilities

    # ------------------------------------------------------------------
    # Validacion contra el perfil PLC
    # ------------------------------------------------------------------
    def validate(self, profile: PLCProfile) -> list[str]:
        problems: list[str] = []
        for sensor in self.sensors:
            tag = profile.tags.get(sensor.tag)
            if tag is None:
                problems.append(f"sensor '{sensor.tag}': falta en el perfil PLC")
            elif tag.modbus_type != "discrete_input":
                problems.append(
                    f"sensor '{sensor.tag}': es {tag.modbus_type}, se esperaba discrete_input")
        for output in self.outputs:
            command = profile.tags.get(output.command)
            if command is None:
                problems.append(f"salida '{output.command}': falta en el perfil PLC")
            elif command.modbus_type != "holding_register":
                problems.append(
                    f"salida '{output.command}': es {command.modbus_type}, "
                    "se esperaba holding_register")
            if output.feedback:
                feedback = profile.tags.get(output.feedback)
                if feedback is None:
                    problems.append(
                        f"salida '{output.feedback}': falta en el perfil PLC")
                elif feedback.modbus_type != "coil":
                    problems.append(
                        f"salida '{output.feedback}': es {feedback.modbus_type}, "
                        "se esperaba coil")
        for alarm in self.alarms:
            tag = profile.tags.get(alarm.tag)
            if tag is None:
                problems.append(f"alarma '{alarm.tag}': falta en el perfil PLC")
            elif tag.modbus_type != "holding_register":
                problems.append(
                    f"alarma '{alarm.tag}': es {tag.modbus_type}, "
                    "se esperaba holding_register")
        return problems
