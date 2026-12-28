"""Evaluacion de reglas antichoque para el forzado manual de salidas.

Las reglas viven en el modelo de maquina (``interlocks``) para poder
anadirlas cuando se conozcan los choques reales entre valvulas. Este modulo
es puro (sin Qt) y lo usan el HMI y ``MachineService``; el PLC conserva la
ultima palabra cuando las reglas se trasladan a IL.
"""

from __future__ import annotations

from collections.abc import Iterable

from hmi.logic.machine import MachineModel
from hmi.logic.view_models import OutputItem


def _by_tag(items: Iterable[OutputItem]) -> dict[str, OutputItem]:
    return {item.tag: item for item in items}


def _activa_para_choque(item: OutputItem) -> bool:
    """Activa si se ha pedido o si la realimentacion fisica sigue activa."""
    return bool(item.on or item.actual)


def _activa_confirmada(item: OutputItem) -> bool:
    """Activa confirmada: exige realimentacion si el modelo la tiene."""
    if item.actual_tag:
        return bool(item.actual)
    return bool(item.on)


def output_block_reason(model: MachineModel, items: Iterable[OutputItem],
                        tag: str) -> str | None:
    """Devuelve el motivo por el que no se puede activar ``tag``, o None."""
    rule = model.interlocks.get(tag)
    if rule is None:
        return None
    por_tag = _by_tag(items)
    for ref in rule.requires_on:
        item = por_tag.get(ref)
        if item is None or not _activa_confirmada(item):
            return f"Primero activa {model.output_label(ref)}."
    for ref in rule.requires_off:
        item = por_tag.get(ref)
        if item is not None and _activa_para_choque(item):
            return f"Apaga antes {model.output_label(ref)}."
    return None


def blocked_outputs(model: MachineModel,
                    items: Iterable[OutputItem]) -> dict[str, str]:
    """Mapa tag -> motivo para todas las salidas bloqueadas ahora mismo."""
    lista = list(items)
    result: dict[str, str] = {}
    for item in lista:
        if item.on:
            continue
        motivo = output_block_reason(model, lista, item.tag)
        if motivo:
            result[item.tag] = motivo
    return result
