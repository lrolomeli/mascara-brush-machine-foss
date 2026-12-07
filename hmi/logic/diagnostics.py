"""Logica del lector de diagnostico Modbus (solo lectura).

Traduce direcciones de la UI (VW/VD/Q/I) a peticiones Modbus y formatea los
resultados. No conoce Qt ni el worker.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DiagRequest:
    label: str
    area: str          # holding | coil | discrete
    address: int       # direccion Modbus cruda
    count: int         # 1 o 2
    dtype: str         # word | dword | bool


@dataclass(frozen=True)
class DiagResult:
    label: str
    area: str
    address: int
    dtype: str
    value: int | bool
    text: str
    hex_text: str
    bin_text: str
    detail: str = ""
    error: str = ""


AREA_LABELS = {
    "VW": "VW (holding)",
    "VD": "VD (holding 32 bits)",
    "Q": "Q (coils)",
    "I": "I (discrete)",
}

AREA_KEYS = tuple(AREA_LABELS.keys())

PRESETS = {
    "Alarmas": "VW404, VW420, VW422, VW424, VW428, VW120, VW122",
    "Servo": "VW120, VW122, VD116, VW70, VW72, VW74, VW76, VW78, VW80, VW82",
    "E/S": "I0.0, I0.1, I0.2, I0.3, Q1.0, Q1.1, Q2.0, Q3.0",
}

_NUM = r"(\d+)"
_RE_VW = re.compile(rf"^VW{_NUM}$", re.IGNORECASE)
_RE_VD = re.compile(rf"^VD{_NUM}$", re.IGNORECASE)
_RE_Q_BIT = re.compile(rf"^Q{_NUM}\.{_NUM}$", re.IGNORECASE)
_RE_I_BIT = re.compile(rf"^I{_NUM}\.{_NUM}$", re.IGNORECASE)
_RE_Q_RAW = re.compile(rf"^Q{_NUM}$", re.IGNORECASE)
_RE_I_RAW = re.compile(rf"^I{_NUM}$", re.IGNORECASE)
_RE_NUM = re.compile(rf"^{_NUM}$")


def vw_to_holding(vw: int) -> int:
    """Kinco: holding = 100 + VW/2. Solo VW pares."""
    if vw < 0 or vw % 2 != 0:
        raise ValueError(f"VW{vw}: usa una direccion VW par (Kinco Error 041)")
    return 100 + vw // 2


def _bit_address(byte: int, bit: int) -> int:
    if byte < 0 or not 0 <= bit <= 7:
        raise ValueError(f"bit invalido: {byte}.{bit}")
    return byte * 8 + bit


def _default_request(token: str, default_area: str) -> DiagRequest:
    if default_area == "VW":
        vw = int(token)
        return DiagRequest(token, "holding", vw_to_holding(vw), 1, "word")
    if default_area == "VD":
        vd = int(token)
        return DiagRequest(token, "holding", vw_to_holding(vd), 2, "dword")
    if default_area == "Q":
        return DiagRequest(token, "coil", int(token), 1, "bool")
    if default_area == "I":
        return DiagRequest(token, "discrete", int(token), 1, "bool")
    raise ValueError(f"area desconocida: {default_area}")


def parse_token(token: str, default_area: str = "VW") -> DiagRequest:
    raw = token.strip().replace("%", "")
    if not raw:
        raise ValueError("token vacio")

    m = _RE_VW.match(raw)
    if m:
        vw = int(m.group(1))
        return DiagRequest(raw, "holding", vw_to_holding(vw), 1, "word")

    m = _RE_VD.match(raw)
    if m:
        vd = int(m.group(1))
        return DiagRequest(raw, "holding", vw_to_holding(vd), 2, "dword")

    m = _RE_Q_BIT.match(raw)
    if m:
        return DiagRequest(raw, "coil",
                           _bit_address(int(m.group(1)), int(m.group(2))),
                           1, "bool")

    m = _RE_I_BIT.match(raw)
    if m:
        return DiagRequest(raw, "discrete",
                           _bit_address(int(m.group(1)), int(m.group(2))),
                           1, "bool")

    m = _RE_Q_RAW.match(raw)
    if m:
        return DiagRequest(raw, "coil", int(m.group(1)), 1, "bool")

    m = _RE_I_RAW.match(raw)
    if m:
        return DiagRequest(raw, "discrete", int(m.group(1)), 1, "bool")

    if _RE_NUM.match(raw):
        return _default_request(raw, default_area)

    raise ValueError(f"direccion no reconocida: {token}")


def parse_tokens(text: str, default_area: str = "VW") -> list[DiagRequest]:
    """Acepta comas, punto y coma, espacios o saltos de linea."""
    if default_area not in AREA_KEYS:
        raise ValueError(f"area desconocida: {default_area}")
    parts = [p for p in re.split(r"[,;\s]+", text.strip()) if p]
    if not parts:
        raise ValueError("introduce al menos una direccion")
    return [parse_token(p, default_area) for p in parts]


def result_from_values(req: DiagRequest, values: list[int | bool],
                       error: str = "") -> DiagResult:
    if error:
        return DiagResult(req.label, req.area, req.address, req.dtype,
                          value=0, text="ERROR", hex_text="", bin_text="",
                          error=error)

    if req.dtype == "bool":
        value = bool(values[0]) if values else False
        return DiagResult(req.label, req.area, req.address, req.dtype,
                          value=value, text="ON" if value else "OFF",
                          hex_text="", bin_text="",
                          detail=f"{req.area} {req.address}")

    if req.dtype == "dword":
        lo = int(values[0]) if len(values) > 0 else 0
        hi = int(values[1]) if len(values) > 1 else 0
        value = ((hi & 0xFFFF) << 16) | (lo & 0xFFFF)
        return DiagResult(req.label, req.area, req.address, req.dtype,
                          value=value, text=str(value),
                          hex_text=f"0x{value:08X}",
                          bin_text=f"0b{value:032b}",
                          detail=f"holding {req.address}/{req.address + 1} "
                                 f"lo={lo} hi={hi}")

    value = int(values[0]) if values else 0
    return DiagResult(req.label, req.area, req.address, req.dtype,
                      value=value, text=str(value),
                      hex_text=f"0x{value:04X}",
                      bin_text=f"0b{value:016b}",
                      detail=f"{req.area} {req.address}")
