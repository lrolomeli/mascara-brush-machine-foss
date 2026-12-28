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


@dataclass(frozen=True)
class InterlockRule:
    """Regla de compatibilidad para forzar una salida en MANUAL.

    ``requires_on`` exige que esas salidas esten activas y confirmadas;
    ``requires_off`` exige que esas salidas esten apagadas. Las reglas se
    declaran en el modelo de maquina y se pueden dejar vacias hasta definir
    los choques reales entre valvulas.
    """

    command: str
    requires_on: tuple[str, ...] = ()
    requires_off: tuple[str, ...] = ()


@dataclass(frozen=True)
class StepDef:
    value: int
    label: str


@dataclass(frozen=True)
class SubroutineDef:
    id: int
    label: str
    register: str
    steps: tuple[StepDef, ...]
    release_step: int | None = None
    pending: bool = False

    @property
    def values(self) -> tuple[int, ...]:
        return tuple(step.value for step in self.steps)


@dataclass(frozen=True)
class MiniRoutineDef:
    """Mini-rutina funcional: unidad que se ejecuta completa en depuracion."""

    id: str
    sub_id: int
    label: str
    entry: int
    steps: tuple[int, ...]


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
    subroutines: list[SubroutineDef] = field(default_factory=list)
    mini_routines: list[MiniRoutineDef] = field(default_factory=list)
    diagnostics_presets: dict[str, str] = field(default_factory=dict)
    interlocks: dict[str, InterlockRule] = field(default_factory=dict)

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
        raw_steps = raw.get("steps", {}) or {}
        subroutines = cls._parse_steps(path, raw_steps)
        mini_routines = cls._parse_mini_routines(
            path, raw_steps.get("mini_routines", []) if isinstance(raw_steps, dict) else [],
            subroutines)
        interlocks = cls._parse_interlocks(
            path, raw.get("interlocks", []), outputs)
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
            subroutines=subroutines,
            mini_routines=mini_routines,
            diagnostics_presets={str(k): str(v) for k, v in presets.items()},
            interlocks=interlocks,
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

    @staticmethod
    def _parse_interlocks(path: Path, raw: list,
                          outputs: list[OutputDef]) -> dict[str, InterlockRule]:
        """Lee las reglas antichoque declaradas en el modelo de maquina.

        Formato::

            "interlocks": [
                {
                    "command": "CMD_Y8",
                    "requires_on": ["CMD_Y6"],
                    "requires_off": ["CMD_Y9", "CMD_Y7"]
                }
            ]

        Por defecto la lista esta vacia: las reglas se anaden cuando se
        conocen los choques reales entre valvulas.
        """
        if not isinstance(raw, list):
            raise MachineError(f"{path.name}: 'interlocks' debe ser una lista")
        validos = {item.command for item in outputs}
        result: dict[str, InterlockRule] = {}
        for item in raw:
            if not isinstance(item, dict):
                raise MachineError(f"{path.name}: regla invalida: {item!r}")
            command = str(item.get("command", "")).strip()
            if not command:
                raise MachineError(
                    f"{path.name}: regla sin 'command': {item!r}")
            if command not in validos:
                raise MachineError(
                    f"{path.name}: regla para salida desconocida: {command}")
            if command in result:
                raise MachineError(
                    f"{path.name}: regla duplicada para {command}")
            campos: dict[str, tuple[str, ...]] = {}
            for campo in ("requires_on", "requires_off"):
                refs = item.get(campo, []) or []
                if not isinstance(refs, list):
                    raise MachineError(
                        f"{path.name}: {campo} de {command} debe ser lista")
                normalizadas = tuple(str(ref) for ref in refs)
                for ref in normalizadas:
                    if ref == command:
                        raise MachineError(
                            f"{path.name}: {command} no puede depender de si misma")
                    if ref not in validos:
                        raise MachineError(
                            f"{path.name}: regla de {command} referencia "
                            f"salida desconocida: {ref}")
                campos[campo] = tuple(dict.fromkeys(normalizadas))
            solapadas = set(campos["requires_on"]) & set(campos["requires_off"])
            if solapadas:
                raise MachineError(
                    f"{path.name}: {command} exige encender y apagar a la vez: "
                    f"{', '.join(sorted(solapadas))}")
            result[command] = InterlockRule(
                command=command,
                requires_on=campos["requires_on"],
                requires_off=campos["requires_off"])
        return result

    @staticmethod
    def _parse_mini_routines(path: Path, raw: list,
                             subroutines: list[SubroutineDef]) -> list[MiniRoutineDef]:
        """Lee las mini-rutinas de depuracion (``steps.mini_routines``)."""
        if not raw:
            return []
        if not isinstance(raw, list):
            raise MachineError(f"{path.name}: mini_routines debe ser una lista")
        subs = {sub.id: sub for sub in subroutines}
        usados: dict[int, str] = {}
        ids: set[str] = set()
        result: list[MiniRoutineDef] = []
        for item in raw:
            if not isinstance(item, dict):
                raise MachineError(f"{path.name}: mini-rutina invalida: {item!r}")
            mr_id = str(item.get("id", "")).strip()
            if not mr_id:
                raise MachineError(f"{path.name}: mini-rutina sin id")
            if mr_id in ids:
                raise MachineError(f"{path.name}: mini-rutina duplicada: {mr_id}")
            ids.add(mr_id)
            try:
                sub_id = int(item.get("sub", 1))
                entry = int(item["entry"])
                pasos = tuple(int(v) for v in (item.get("steps") or []))
            except (KeyError, TypeError, ValueError) as exc:
                raise MachineError(
                    f"{path.name}: mini-rutina {mr_id} con valores no numericos") from exc
            sub = subs.get(sub_id)
            if sub is None:
                raise MachineError(
                    f"{path.name}: mini-rutina {mr_id} apunta a sub {sub_id} inexistente")
            if not pasos:
                raise MachineError(
                    f"{path.name}: mini-rutina {mr_id} sin pasos")
            if entry not in pasos:
                raise MachineError(
                    f"{path.name}: entrada {entry} de {mr_id} no esta en sus pasos")
            for paso in pasos:
                if paso not in sub.values:
                    raise MachineError(
                        f"{path.name}: {mr_id} usa paso {paso} inexistente en sub {sub_id}")
                if paso in usados:
                    raise MachineError(
                        f"{path.name}: paso {paso} repetido en {usados[paso]} y {mr_id}")
                usados[paso] = mr_id
            result.append(MiniRoutineDef(
                id=mr_id, sub_id=sub_id,
                label=str(item.get("label", mr_id)),
                entry=entry, steps=pasos))
        return result

    @staticmethod
    def _parse_steps(path: Path, raw: dict) -> list[SubroutineDef]:
        if not raw:
            return []
        if not isinstance(raw, dict):
            raise MachineError(f"{path.name}: 'steps' debe ser un objeto")
        items = raw.get("subroutines", [])
        if not isinstance(items, list):
            raise MachineError(f"{path.name}: steps.subroutines debe ser una lista")

        result: list[SubroutineDef] = []
        ids: set[int] = set()
        valores: dict[int, int] = {}
        for item in items:
            if not isinstance(item, dict):
                raise MachineError(f"{path.name}: subrutina invalida: {item!r}")
            try:
                sub_id = int(item["id"])
            except (KeyError, TypeError, ValueError) as exc:
                raise MachineError(
                    f"{path.name}: subrutina sin 'id' valido: {item!r}") from exc
            if sub_id <= 0:
                raise MachineError(f"{path.name}: id de subrutina debe ser > 0")
            if sub_id in ids:
                raise MachineError(f"{path.name}: subrutina {sub_id} duplicada")
            ids.add(sub_id)

            register = str(item.get("register", "")).strip()
            if not register:
                raise MachineError(
                    f"{path.name}: subrutina {sub_id} sin 'register'")
            etiqueta = str(item.get("label", f"Subrutina {sub_id}"))

            raw_steps = item.get("steps", item.get("items", []))
            if not isinstance(raw_steps, list) or not raw_steps:
                raise MachineError(
                    f"{path.name}: subrutina {sub_id} sin pasos")
            pasos: list[StepDef] = []
            anterior: int | None = None
            for paso in raw_steps:
                if not isinstance(paso, dict) or "value" not in paso:
                    raise MachineError(
                        f"{path.name}: paso invalido en sub {sub_id}: {paso!r}")
                try:
                    valor = int(paso["value"])
                except (TypeError, ValueError) as exc:
                    raise MachineError(
                        f"{path.name}: paso no numerico en sub {sub_id}") from exc
                if anterior is not None and valor <= anterior:
                    raise MachineError(
                        f"{path.name}: pasos de sub {sub_id} deben ser crecientes")
                if valor in valores:
                    raise MachineError(
                        f"{path.name}: paso {valor} repetido "
                        f"(sub {valores[valor]} y sub {sub_id})")
                valores[valor] = sub_id
                anterior = valor
                pasos.append(StepDef(valor, str(paso.get("label", valor))))

            release = item.get("release")
            if release is not None:
                try:
                    release = int(release)
                except (TypeError, ValueError) as exc:
                    raise MachineError(
                        f"{path.name}: release no numerico en sub {sub_id}") from exc
                if release not in [step.value for step in pasos]:
                    raise MachineError(
                        f"{path.name}: release {release} no es un paso "
                        f"de la sub {sub_id}")

            result.append(SubroutineDef(
                id=sub_id,
                label=etiqueta,
                register=register,
                steps=tuple(pasos),
                release_step=release,
                pending=bool(item.get("pending", False)),
            ))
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

    def output_label(self, command: str) -> str:
        for output in self.outputs:
            if output.command == command:
                return output.label
        return command

    # ------------------------------------------------------------------
    # Catalogo de pasos
    # ------------------------------------------------------------------
    def subroutine(self, sub_id: int) -> SubroutineDef | None:
        for sub in self.subroutines:
            if sub.id == sub_id:
                return sub
        return None

    def mini_routines_for(self, sub_id: int) -> list[MiniRoutineDef]:
        return [mr for mr in self.mini_routines if mr.sub_id == sub_id]

    def mini_routine_for_step(self, sub_id: int,
                              step: int) -> MiniRoutineDef | None:
        for mr in self.mini_routines:
            if mr.sub_id == sub_id and step in mr.steps:
                return mr
        return None

    def is_valid_target(self, sub_id: int, step: int) -> bool:
        sub = self.subroutine(sub_id)
        return sub is not None and step in sub.values

    def step_label(self, sub_id: int, step: int) -> str:
        sub = self.subroutine(sub_id)
        if sub is not None:
            for item in sub.steps:
                if item.value == step:
                    return item.label
        return str(step)

    def _flat_steps(self) -> list[tuple[int, int]]:
        return [(sub.id, step.value)
                for sub in self.subroutines
                for step in sub.steps]

    def previous_target(self, sub_id: int,
                        step: int) -> tuple[int, int] | None:
        """Paso anterior en el orden global Sub1 -> Sub2 -> Sub3."""
        plano = self._flat_steps()
        try:
            indice = plano.index((sub_id, step))
        except ValueError:
            return None
        return plano[indice - 1] if indice > 0 else None

    def next_target(self, sub_id: int, step: int) -> tuple[int, int] | None:
        plano = self._flat_steps()
        try:
            indice = plano.index((sub_id, step))
        except ValueError:
            return None
        if indice + 1 < len(plano):
            return plano[indice + 1]
        return None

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
        for sub in self.subroutines:
            tag = profile.tags.get(sub.register)
            if tag is None:
                problems.append(
                    f"subrutina {sub.id}: registro '{sub.register}' "
                    "falta en el perfil PLC")
            elif tag.modbus_type != "holding_register":
                problems.append(
                    f"subrutina {sub.id}: '{sub.register}' es "
                    f"{tag.modbus_type}, se esperaba holding_register")
        if self.subroutines:
            tag = profile.tags.get("SUB_ID")
            if tag is None:
                problems.append("subrutinas: falta 'SUB_ID' en el perfil PLC")
            elif tag.modbus_type != "holding_register":
                problems.append(
                    f"subrutinas: 'SUB_ID' es {tag.modbus_type}, "
                    "se esperaba holding_register")
        return problems
